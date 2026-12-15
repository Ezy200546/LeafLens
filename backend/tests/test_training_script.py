"""Tests for the checkpoint / resume logic of scripts/train_mobilenetv2.py.
They need neither PyTorch nor a database. (The actual training loop needs PyTorch and your dataset: see docs/MODEL.md.)"""
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "train_mobilenetv2.py"
spec = importlib.util.spec_from_file_location("train_mobilenetv2", SCRIPT)
tr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tr)          # importing must NOT start training or import torch


@pytest.fixture(scope="session", autouse=True)
def _guard():                        # override conftest: these tests do not touch the database
    yield


@pytest.fixture(autouse=True)
def isolated():                      # override conftest: no schema needed
    yield


def test_class_order_is_unchanged():
    assert tr.CLASS_ORDER == ["healthy", "blast", "brown_spot", "bacterial_blight"]


def test_defaults_keep_fresh_training_and_zero_workers():
    a = tr.parse_args([])
    assert a.resume is None and a.workers == 0 and a.lr is None and a.out == "models/mobilenetv2_rice.pt"
    assert tr.resolve_lr(a, resuming=False) == 1e-3
    assert tr.resolve_lr(a, resuming=True) == 1e-4
    assert tr.resolve_lr(tr.parse_args(["--lr", "0.005"]), resuming=True) == 0.005


def test_resume_option_forms(tmp_path):
    out = tmp_path / "best.pt"
    out.write_bytes(b"x")
    assert tr.resolve_resume(tr.parse_args([]), out) is None
    assert tr.resolve_resume(tr.parse_args(["--resume"]), out) == out          # no path: continue from --out
    other = tmp_path / "other.pt"
    other.write_bytes(b"y")
    assert tr.resolve_resume(tr.parse_args(["--resume", str(other)]), out) == other
    with pytest.raises(SystemExit):
        tr.resolve_resume(tr.parse_args(["--resume", str(tmp_path / "missing.pt")]), out)


def test_backup_files_are_protected():
    with pytest.raises(SystemExit):
        tr.check_out_path(Path("models/mobilenetv2_rice_epoch1_backup.pt"))
    tr.check_out_path(Path("models/mobilenetv2_rice.pt"))


def test_only_strictly_better_models_replace_the_best():
    assert tr.is_improvement(0.877, 0.876)
    assert not tr.is_improvement(0.876, 0.876)
    assert not tr.is_improvement(0.80, 0.876)
    assert tr.is_improvement(0.10, -1.0)               # nothing saved yet: first epoch is saved


def test_metadata_roundtrip_and_stale_detection(tmp_path):
    w = tmp_path / "m.pt"
    w.write_bytes(b"weights-1")
    meta = {"classes": tr.CLASS_ORDER, "epoch_total": 7, "weights_sha256_16": tr.file_digest(w)}
    tr.write_meta(w, meta)
    got, note = tr.read_meta(w)
    assert got["epoch_total"] == 7 and note == ""
    w.write_bytes(b"weights-2")                          # weights replaced by hand: metadata no longer applies
    got, note = tr.read_meta(w)
    assert got is None and "does not match" in note
    assert tr.read_meta(tmp_path / "none.pt")[0] is None


def test_class_order_mismatch_is_refused():
    tr.check_classes({"classes": tr.CLASS_ORDER})
    tr.check_classes(None)
    with pytest.raises(SystemExit):
        tr.check_classes({"classes": ["blast", "healthy", "brown_spot", "bacterial_blight"]})


def test_previous_best_is_copied_not_moved(tmp_path):
    out = tmp_path / "mobilenetv2_rice.pt"
    out.write_bytes(b"old best")
    tr.write_meta(out, {"best_val_accuracy": 0.876})
    dest = tr.backup_previous(out)
    assert out.read_bytes() == b"old best" and dest.read_bytes() == b"old best"
    assert dest != out and "_before_" in dest.name and tr.meta_path(dest).is_file()
    assert json.loads(tr.meta_path(dest).read_text())["best_val_accuracy"] == 0.876


def test_initial_best_uses_the_starting_model_even_when_out_is_missing():
    assert tr.initial_best(0.876, None) == 0.876        # resume, --out does not exist yet (the reported bug)
    assert tr.initial_best(0.876, 0.90) == 0.90         # existing output is better
    assert tr.initial_best(0.876, 0.80) == 0.876        # existing output is worse
    assert tr.initial_best(None, 0.80) == 0.80          # fresh training, output exists
    assert tr.initial_best(None, None) == -1.0          # fresh training, nothing saved yet: first epoch is saved