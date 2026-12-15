"""Runs main() of scripts/train_mobilenetv2.py end to end against a FAKE stand-in for PyTorch whose accuracy per epoch
is scripted, to check the checkpoint rules. It needs neither PyTorch, a dataset, nor a database.
(It cannot prove the real training works; that needs one real run, see docs/MODEL.md.)"""
import contextlib
import glob
import importlib.util
import json
import pickle
import types
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "train_mobilenetv2.py"
N = 100


@pytest.fixture(scope="session", autouse=True)
def _guard():                        # override conftest: no database here
    yield


@pytest.fixture(autouse=True)
def isolated():
    yield


class Arr(np.ndarray):
    def float(self):
        return self.astype(float).view(Arr)


class Wt:
    def __init__(self, shape):
        self.shape = shape


class Preds:
    def __init__(self, p): self.p = p
    def argmax(self, _): return self
    def cpu(self): return self
    def tolist(self): return self.p


class Batch:
    def __init__(self, l): self.l = l
    def to(self, _): return self
    def tolist(self): return list(self.l)


class FakeModel:
    def __init__(self):
        self.quality, self.classifier, self.last_channel = 0.0, [None, None], 1280
    def parameters(self): return [self]
    def train(self): pass
    def eval(self): pass
    def to(self, _): return self
    def state_dict(self): return {"classifier.1.weight": Wt((4, 1280)), "quality": self.quality}
    def load_state_dict(self, st, strict=True): self.quality = st["quality"]
    def __call__(self, x):
        k = round(self.quality * N)
        return Preds([(i % 4) if i < k else ((i % 4) + 1) % 4 for i in range(N)])


@pytest.fixture
def train(monkeypatch):
    """Returns run(accs, *args): trains len(accs) epochs, epoch i ending with validation accuracy accs[i]."""
    accs = []

    class Sched:
        def __init__(self, opt, T_max): self.opt, self.i = opt, 0
        def step(self):
            self.opt.params[0].quality = accs[self.i]
            self.i += 1

    class Opt:
        def __init__(self, params, lr): self.params, self.lr = params, lr
        def zero_grad(self): pass
        def step(self): pass

    class Ds:
        def __init__(self, *a):
            self.classes = ["healthy", "blast", "brown_spot", "bacterial_blight"]
            self.class_to_idx = {c: i for i, c in enumerate(self.classes)}
            self.samples = [("f", i % 4) for i in range(N)]
            self.targets = [t for _, t in self.samples]
        def __len__(self): return N

    class DL:
        def __init__(self, ds, batch_size=1, sampler=None, **kw): self.ds = ds
        def __iter__(self): yield Batch([0]), Batch([t for _, t in self.ds.samples])

    def mod(name, **kw):
        m = types.ModuleType(name)
        m.__dict__.update(kw)
        monkeypatch.setitem(__import__("sys").modules, name, m)
        return m

    def mnv2(weights=None):
        m = FakeModel()
        m.quality = 0.1 if weights is not None else 0.0
        return m

    tensor = lambda x: np.array(x).view(Arr)                                            # noqa: E731
    nn = mod("torch.nn", Linear=lambda i, o: Wt((o, i)), CrossEntropyLoss=lambda **k: (lambda a, b: types.SimpleNamespace(backward=lambda: None)))
    data = mod("torch.utils.data", DataLoader=DL, WeightedRandomSampler=lambda *a, **k: None)
    mod("torch", nn=nn, tensor=tensor, bincount=lambda t, minlength: np.bincount(np.asarray(t), minlength=minlength).view(Arr),
        cuda=types.SimpleNamespace(is_available=lambda: False), no_grad=contextlib.nullcontext,
        save=lambda o, p: pickle.dump(o, open(p, "wb")), load=lambda p, map_location=None: pickle.load(open(p, "rb")),
        optim=types.SimpleNamespace(AdamW=Opt, lr_scheduler=types.SimpleNamespace(CosineAnnealingLR=Sched)))
    mod("torch.utils", data=data)
    ident = lambda *a, **k: 0                                                           # noqa: E731
    mod("torchvision", datasets=mod("torchvision.datasets", ImageFolder=Ds),
        transforms=mod("torchvision.transforms", Compose=lambda x: x, RandomResizedCrop=ident, RandomHorizontalFlip=ident,
                       RandomVerticalFlip=ident, ColorJitter=ident, RandomApply=ident, GaussianBlur=ident, ToTensor=ident,
                       Normalize=ident, Resize=ident),
        models=mod("torchvision.models", mobilenet_v2=mnv2, MobileNet_V2_Weights=types.SimpleNamespace(IMAGENET1K_V1="x")))
    mod("sklearn", metrics=mod("sklearn.metrics", confusion_matrix=lambda l, p: "CM", classification_report=lambda l, p, **k: "REPORT"))

    spec = importlib.util.spec_from_file_location("train_flow", SCRIPT)
    tr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tr)

    def run(scripted, *args):
        accs[:] = scripted
        tr.main(list(args) + ["--epochs", str(len(scripted))])
    return run


def weights(path, quality):
    pickle.dump({"classifier.1.weight": Wt((4, 1280)), "quality": quality}, open(path, "wb"))


def quality(path):
    return pickle.load(open(path, "rb"))["quality"]


def test_fresh_training_saves_improving_epochs_and_records_best_epoch(train, tmp_path):
    out = tmp_path / "best.pt"
    train([0.5, 0.6, 0.55], "--out", str(out))
    meta = json.loads((tmp_path / "best.json").read_text())
    assert quality(out) == 0.6 and meta["best_val_accuracy"] == 0.6 and meta["epoch_in_run"] == 2
    assert not glob.glob(str(tmp_path / "*_before_*"))          # nothing existed before the run, nothing to back up


# ---------------------------------------------------------------- --resume with --out the SAME file
def test_resume_same_file_worse_epochs_change_nothing(train, tmp_path):
    out = tmp_path / "best.pt"
    weights(out, 0.6)
    before = out.read_bytes()
    train([0.58, 0.59], "--out", str(out), "--resume")
    assert out.read_bytes() == before and not glob.glob(str(tmp_path / "*_before_*"))


def test_resume_same_file_better_epoch_replaces_and_backs_up_once(train, tmp_path):
    out = tmp_path / "best.pt"
    weights(out, 0.6)
    train([0.58, 0.7, 0.75], "--out", str(out), "--resume", "--prior-epochs", "1")
    assert quality(out) == 0.75
    backups = glob.glob(str(tmp_path / "best_before_*.pt"))
    assert len(backups) == 1 and quality(backups[0]) == 0.6
    assert json.loads((tmp_path / "best.json").read_text())["epoch_total"] == 4      # 1 earlier + epoch 3


# ---------------------------------------------------------------- --resume with a DIFFERENT --out (the reported bug)
def test_resume_to_new_file_worse_epochs_produce_no_checkpoint(train, tmp_path, capsys):
    src, out = tmp_path / "source.pt", tmp_path / "new.pt"
    weights(src, 0.7)
    before = src.read_bytes()
    train([0.5, 0.6], "--resume", str(src), "--out", str(out))
    assert not out.exists() and not (tmp_path / "new.json").exists()      # a worse model is NOT saved
    assert src.read_bytes() == before                                      # source untouched
    text = capsys.readouterr().out
    assert "No improved checkpoint was produced" in text and "must beat 0.700" in text


def test_resume_to_new_file_equal_accuracy_is_not_saved(train, tmp_path):
    src, out = tmp_path / "source.pt", tmp_path / "new.pt"
    weights(src, 0.7)
    train([0.7], "--resume", str(src), "--out", str(out))
    assert not out.exists()


def test_resume_to_new_file_saves_only_the_epoch_that_beats_the_source(train, tmp_path):
    src, out = tmp_path / "source.pt", tmp_path / "new.pt"
    weights(src, 0.7)
    before = src.read_bytes()
    train([0.6, 0.8, 0.75], "--resume", str(src), "--out", str(out), "--prior-epochs", "1")
    meta = json.loads((tmp_path / "new.json").read_text())
    assert quality(out) == 0.8 and meta["epoch_in_run"] == 2 and meta["epoch_total"] == 3
    assert meta["resumed_from"] == str(src)
    assert src.read_bytes() == before and not glob.glob(str(tmp_path / "*_before_*"))


def test_bar_is_the_better_of_source_and_existing_out(train, tmp_path):
    src, out = tmp_path / "source.pt", tmp_path / "new.pt"
    weights(src, 0.7)
    weights(out, 0.8)                                  # existing output is better than the source
    before = out.read_bytes()
    train([0.75, 0.79], "--resume", str(src), "--out", str(out))
    assert out.read_bytes() == before                  # beat the source but not the existing output: unchanged
    weights(out, 0.6)                                  # existing output is worse than the source
    before = out.read_bytes()
    train([0.65, 0.69], "--resume", str(src), "--out", str(out))
    assert out.read_bytes() == before                  # beat the existing output but not the source: unchanged
    train([0.65, 0.72], "--resume", str(src), "--out", str(out))
    assert quality(out) == 0.72 and len(glob.glob(str(tmp_path / "new_before_*.pt"))) == 1


# ---------------------------------------------------------------- protection
def test_protected_backup_can_be_read_but_never_written(train, tmp_path):
    bk = tmp_path / "mobilenetv2_rice_epoch1_backup.pt"
    weights(bk, 0.6)
    before = bk.read_bytes()
    out = tmp_path / "continued.pt"
    train([0.7], "--resume", str(bk), "--out", str(out))           # resuming FROM the backup is fine
    assert quality(out) == 0.7 and bk.read_bytes() == before
    with pytest.raises(SystemExit, match="protected"):
        train([0.9], "--resume", str(out), "--out", str(bk))        # writing TO it is refused


def test_wrong_architecture_is_refused(train, tmp_path):
    bad = tmp_path / "bad.pt"
    pickle.dump({"classifier.1.weight": Wt((1000, 1280)), "quality": 0.9}, open(bad, "wb"))
    with pytest.raises(SystemExit, match="4-class"):
        train([0.9], "--resume", str(bad), "--out", str(tmp_path / "o.pt"))
    assert not (tmp_path / "o.pt").exists()