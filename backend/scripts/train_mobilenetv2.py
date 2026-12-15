"""Fine-tune MobileNetV2 on a rice-leaf dataset (needs: pip install torch torchvision scikit-learn).

Dataset layout (ImageFolder). Folder names MUST be exactly these four:
    dataset/
      train/ healthy/ blast/ brown_spot/ bacterial_blight/
      val/   healthy/ blast/ brown_spot/ bacterial_blight/

FRESH training (starts from ImageNet weights):
    python scripts/train_mobilenetv2.py --data dataset --epochs 15

RESUME training (continues from weights you already trained; default file is --out):
    python scripts/train_mobilenetv2.py --data dataset --epochs 10 --resume
    python scripts/train_mobilenetv2.py --data dataset --epochs 10 --resume models/mobilenetv2_rice.pt

Safe try-out that cannot touch your real model:
    python scripts/train_mobilenetv2.py --data dataset --epochs 1 --resume --out models/trial.pt

Checkpoint rules
  * The file at --out (default models/mobilenetv2_rice.pt) is the BEST model. It is a plain state_dict, exactly the
    format leaflens/classifier.py loads. It is only replaced when a new epoch has a HIGHER validation accuracy than
    the model already there (the existing file is evaluated on the current validation set first).
  * Before the first replacement in a run, the old best is copied to  <name>_before_<UTC time>.pt .
  * Files whose name contains "backup" (e.g. mobilenetv2_rice_epoch1_backup.pt) are never written to.
  * <name>.json next to the weights records the best accuracy, the epoch that achieved it, the class order, ...
Restart the backend after training so it loads the new weights.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from leaflens.knowledge import CLASS_ORDER  # noqa: E402

FEATURES = 1280                 # MobileNetV2 last_channel
LR_FRESH, LR_RESUME = 1e-3, 1e-4  # resuming uses a gentler default so a good model is not disturbed


# ----------------------------------------------------------------------------- pure helpers (no torch needed)
def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Train / resume MobileNetV2 for LeafLens")
    p.add_argument("--data", default="dataset")
    p.add_argument("--epochs", type=int, default=15)
    p.add_argument("--batch", type=int, default=32)
    p.add_argument("--lr", type=float, default=None,
                   help=f"learning rate (default {LR_FRESH} for fresh training, {LR_RESUME} when resuming)")
    p.add_argument("--out", default="models/mobilenetv2_rice.pt", help="best-model file (never replaced by a worse model)")
    p.add_argument("--resume", nargs="?", const="", default=None, metavar="WEIGHTS",
                   help="continue from rice-leaf weights instead of ImageNet. Without a path, uses --out")
    p.add_argument("--prior-epochs", type=int, default=None,
                   help="epochs already trained in the resumed weights, if no .json file records it")
    p.add_argument("--workers", type=int, default=0,
                   help="DataLoader worker processes. Keep 0 on Windows unless you need speed (see docs/MODEL.md)")
    return p.parse_args(argv)


def check_out_path(out: Path):
    if "backup" in out.name.lower():
        raise SystemExit(f"Refusing to write to '{out}': files with 'backup' in the name are protected.")


def resolve_resume(a, out: Path):
    """Path of the weights to resume from, or None for fresh training."""
    if a.resume is None:
        return None
    path = out if a.resume == "" else Path(a.resume)
    if not path.is_file():
        raise SystemExit(f"--resume: weights file not found: {path}")
    return path


def resolve_lr(a, resuming: bool) -> float:
    return a.lr if a.lr is not None else (LR_RESUME if resuming else LR_FRESH)


def is_improvement(acc: float, best_acc: float) -> bool:
    """Strictly better only. Equal or worse never replaces the saved best."""
    return acc > best_acc


def initial_best(start_acc, out_acc) -> float:
    """The bar the first epoch must beat: the better of the starting (resumed) model and the model already at --out.
    Either may be None (fresh training has no starting model; --out may not exist yet). -1.0 only if both are None."""
    known = [x for x in (start_acc, out_acc) if x is not None]
    return max(known) if known else -1.0


def same_file(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except OSError:
        return False


def file_digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def meta_path(weights: Path) -> Path:
    return weights.with_suffix(".json")


def read_meta(weights: Path):
    """(meta, note). meta is None when missing, unreadable, or written for different weights."""
    mp = meta_path(weights)
    if not mp.is_file():
        return None, f"no {mp.name} next to the weights"
    try:
        meta = json.loads(mp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, f"{mp.name} could not be read"
    if meta.get("weights_sha256_16") != file_digest(weights):
        return None, f"{mp.name} does not match this weights file (weights were replaced or edited)"
    return meta, ""


def check_classes(meta):
    """A saved class order that differs from CLASS_ORDER would silently relabel diseases: refuse."""
    if meta is not None and meta.get("classes") is not None and meta["classes"] != CLASS_ORDER:
        raise SystemExit(f"Class order in the checkpoint metadata {meta['classes']} differs from CLASS_ORDER "
                         f"{CLASS_ORDER}. Refusing to continue.")


def write_meta(weights: Path, meta: dict):
    mp = meta_path(weights)
    tmp = mp.with_name(mp.name + ".tmp")
    tmp.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    os.replace(tmp, mp)


def backup_previous(out: Path) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = out.with_name(f"{out.stem}_before_{stamp}{out.suffix}")
    shutil.copy2(out, dest)
    if meta_path(out).is_file():
        shutil.copy2(meta_path(out), meta_path(dest))
    return dest


# ----------------------------------------------------------------------------- torch helpers
def atomic_save(state, path: Path):
    """Write to a temporary file, then rename, so a crash can never leave a half-written best model."""
    import torch
    tmp = path.with_name(path.name + ".tmp")
    torch.save(state, tmp)
    os.replace(tmp, path)


def build_model(imagenet: bool):
    from torch import nn
    from torchvision import models
    m = models.mobilenet_v2(weights=models.MobileNet_V2_Weights.IMAGENET1K_V1 if imagenet else None)
    m.classifier[1] = nn.Linear(m.last_channel, len(CLASS_ORDER))   # same head the classifier expects: 4 outputs
    return m


def load_weights(model, path: Path, dev):
    """Load rice-leaf weights (plain state_dict, as classifier.py does) and verify the architecture matches."""
    import torch
    state = torch.load(path, map_location=dev)
    if isinstance(state, dict):
        for key in ("model_state_dict", "state_dict"):
            if key in state and isinstance(state[key], dict):
                state = state[key]
                break
    w = state.get("classifier.1.weight") if isinstance(state, dict) else None
    if w is None or tuple(w.shape) != (len(CLASS_ORDER), FEATURES):
        got = None if w is None else tuple(w.shape)
        raise SystemExit(f"{path} is not a {len(CLASS_ORDER)}-class MobileNetV2 rice-leaf checkpoint "
                         f"(classifier.1.weight shape {got}, expected {(len(CLASS_ORDER), FEATURES)}).")
    try:
        model.load_state_dict(state, strict=True)
    except RuntimeError as e:
        raise SystemExit(f"{path} does not match the MobileNetV2 architecture used by LeafLens: {e}")


# ----------------------------------------------------------------------------- training
def main(argv=None):
    a = parse_args(argv)
    out = Path(a.out)
    check_out_path(out)
    resume = resolve_resume(a, out)
    lr = resolve_lr(a, resume is not None)

    import torch
    from torch import nn
    from torch.utils.data import DataLoader, WeightedRandomSampler
    from torchvision import datasets, transforms

    mean, std = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]
    # Strong colour/lighting augmentation helps the lab-to-field gap named in the proposal.
    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(224, scale=(0.6, 1.0)),
        transforms.RandomHorizontalFlip(), transforms.RandomVerticalFlip(),
        transforms.ColorJitter(brightness=0.4, contrast=0.3, saturation=0.3, hue=0.03),
        transforms.RandomApply([transforms.GaussianBlur(5)], p=0.2),
        transforms.ToTensor(), transforms.Normalize(mean, std),
    ])
    val_tf = transforms.Compose([transforms.Resize((224, 224)), transforms.ToTensor(), transforms.Normalize(mean, std)])

    train_ds = datasets.ImageFolder(Path(a.data) / "train", train_tf)
    val_ds = datasets.ImageFolder(Path(a.data) / "val", val_tf)
    # Keep the class index order identical to CLASS_ORDER, which the app uses.
    assert sorted(train_ds.classes) == sorted(CLASS_ORDER), f"folders must be {CLASS_ORDER}, got {train_ds.classes}"
    assert sorted(val_ds.classes) == sorted(CLASS_ORDER), f"val folders must be {CLASS_ORDER}, got {val_ds.classes}"
    remap = {train_ds.class_to_idx[c]: i for i, c in enumerate(CLASS_ORDER)}
    vremap = {val_ds.class_to_idx[c]: i for i, c in enumerate(CLASS_ORDER)}
    train_ds.samples = [(f, remap[t]) for f, t in train_ds.samples]
    val_ds.samples = [(f, vremap[t]) for f, t in val_ds.samples]
    train_ds.targets = [t for _, t in train_ds.samples]

    # Unbalanced dataset (a named risk): oversample small classes.
    counts = torch.bincount(torch.tensor(train_ds.targets), minlength=len(CLASS_ORDER)).float()
    weights = (1.0 / counts)[torch.tensor(train_ds.targets)]
    sampler = WeightedRandomSampler(weights, num_samples=len(weights), replacement=True)

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    # Worker processes: 0 = load images in the main process (safe everywhere). With workers > 0 Windows starts
    # each worker by re-importing this file; that is safe here because all work happens inside main() below.
    dl_kw = {"num_workers": a.workers, "pin_memory": dev == "cuda"}
    if a.workers > 0:
        dl_kw["persistent_workers"] = True
    train_dl = DataLoader(train_ds, batch_size=a.batch, sampler=sampler, **dl_kw)
    val_dl = DataLoader(val_ds, batch_size=a.batch, **dl_kw)

    def accuracy(model):
        model.eval()
        preds, labels = [], []
        with torch.no_grad():
            for x, y in val_dl:
                preds += model(x.to(dev)).argmax(1).cpu().tolist()
                labels += y.tolist()
        return sum(int(p_ == l_) for p_, l_ in zip(preds, labels)) / len(labels), preds, labels

    # ---- starting model
    prior_epochs, resumed_from = 0, None
    if resume is not None:
        m = build_model(imagenet=False)
        load_weights(m, resume, dev)
        meta, note = read_meta(resume)
        check_classes(meta)
        if a.prior_epochs is not None:
            prior_epochs = a.prior_epochs
        elif meta is not None:
            prior_epochs = int(meta.get("epoch_total", 0))
        else:
            print(f"Note: {note}; assuming 0 earlier epochs (use --prior-epochs N to set it).")
        resumed_from = str(resume)
        print(f"RESUMING from {resume} (earlier epochs: {prior_epochs}, learning rate {lr})")
    else:
        m = build_model(imagenet=True)
        print(f"FRESH training from ImageNet weights (learning rate {lr})")
    m.to(dev)

    # ---- the bar a new epoch must beat, measured on THIS validation set:
    #      the better of (a) the model we start from when resuming and (b) the model already saved at --out.
    #      The resume source is only ever read; nothing is written to it unless it IS --out.
    out_existed_at_start = out.is_file()          # only a model that existed BEFORE this run gets backed up
    start_acc, out_acc = None, None
    if resume is not None:
        start_acc = accuracy(m)[0]
        print(f"Validation accuracy of the starting weights ({resume}): {start_acc:.3f}")
    if out_existed_at_start:
        if resume is not None and same_file(resume, out):
            out_acc = start_acc
        else:
            ref = build_model(imagenet=False)
            load_weights(ref, out, dev)
            ref.to(dev)
            out_acc = accuracy(ref)[0]
            del ref
            print(f"Existing model at {out}: validation accuracy {out_acc:.3f}")
    best_acc = initial_best(start_acc, out_acc)
    if best_acc >= 0:
        print(f"A trained epoch must beat {best_acc:.3f} to be saved to {out}.")
    else:
        print(f"No model at {out} yet; the first epoch will be saved.")

    opt = torch.optim.AdamW(m.parameters(), lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=a.epochs)
    loss_fn = nn.CrossEntropyLoss(label_smoothing=0.05)

    out.parent.mkdir(parents=True, exist_ok=True)
    run_best_acc, run_best_ep = -1.0, None        # best epoch of THIS run (whether or not it beat the saved model)
    saved_acc, saved_ep = None, None              # best epoch of this run that was actually saved
    backed_up = None
    for ep in range(1, a.epochs + 1):
        m.train()
        for x, y in train_dl:
            opt.zero_grad()
            loss_fn(m(x.to(dev)), y.to(dev)).backward()
            opt.step()
        sched.step()
        acc = accuracy(m)[0]
        total = prior_epochs + ep
        line = f"epoch {ep}/{a.epochs} (total {total})  val accuracy {acc:.3f}"
        if acc > run_best_acc:
            run_best_acc, run_best_ep = acc, ep
        if is_improvement(acc, best_acc):
            if backed_up is None and out_existed_at_start:
                backed_up = backup_previous(out)
                print(f"  previous best copied to {backed_up}")
            atomic_save(m.state_dict(), out)
            write_meta(out, {
                "format": 1, "architecture": "mobilenet_v2", "classes": CLASS_ORDER,
                "best_val_accuracy": round(acc, 6), "epoch_in_run": ep, "epoch_total": total,
                "saved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "resumed_from": resumed_from, "learning_rate": lr, "epochs_requested": a.epochs,
                "train_images": len(train_ds), "val_images": len(val_ds), "weights_sha256_16": file_digest(out),
            })
            best_acc, saved_acc, saved_ep = acc, acc, ep
            print(line + "  -> NEW BEST, saved")
        else:
            print(line + f"  (not better than best {best_acc:.3f}; saved model unchanged)")

    # ---- summary
    print("\n=== Training summary ===")
    print(f"Best validation accuracy this run: {run_best_acc:.3f} at epoch {run_best_ep} of {a.epochs} "
          f"(total epoch {prior_epochs + run_best_ep})")
    if saved_ep is None and out_existed_at_start:
        print(f"No epoch beat the best model ({best_acc:.3f}); {out} was NOT changed.")
    elif saved_ep is None:
        print(f"No improved checkpoint was produced: no epoch beat the starting model ({best_acc:.3f}). "
              f"Nothing was written to {out}" + (f"; {resume} is unchanged." if resume is not None else "."))
    else:
        print(f"Saved best model: {out}  accuracy {saved_acc:.3f}, from epoch {saved_ep} of this run "
              f"(total epoch {prior_epochs + saved_ep})")

    # ---- report for the Robustness deliverable, always on the best saved model
    if not out.is_file():
        print("\n(No checkpoint at --out, so no new report. Train longer, lower --lr, or check the dataset.)")
    else:
        from sklearn.metrics import classification_report, confusion_matrix
        load_weights(m, out, dev)
        acc, preds, labels = accuracy(m)
        print(f"\nReport for the best saved model ({out}), validation accuracy {acc:.3f}")
        print("Confusion matrix (rows = true, cols = predicted):", CLASS_ORDER)
        print(confusion_matrix(labels, preds))
        print(classification_report(labels, preds, target_names=CLASS_ORDER, digits=3))


if __name__ == "__main__":      # required on Windows: worker processes re-import this file
    main()