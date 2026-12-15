"""Disease classification with the real MobileNetV2 model. There is NO fallback.

If the trained weights (or PyTorch) are missing, `predict` raises ModelUnavailable and the API answers
"model not available". The app never shows an invented diagnosis.

To make detection work you need:
  1. a rice-leaf dataset arranged as dataset/train/<class>/*.jpg and dataset/val/<class>/*.jpg
  2. `pip install torch torchvision scikit-learn`
  3. `python scripts/train_mobilenetv2.py --data dataset`   -> creates models/mobilenetv2_rice.pt
Full instructions: docs/MODEL.md
"""
import hashlib

import numpy as np

from . import config
from .knowledge import CLASS_ORDER
from .quality import preprocess


class ModelUnavailable(Exception):
    def __init__(self, missing):
        super().__init__("; ".join(missing))
        self.missing = missing


_cache = {"model": None, "version": None, "error": None, "tried": False}


def reset():
    """Forget the loaded model (used after training, and by tests)."""
    _cache.update(model=None, version=None, error=None, tried=False)


def _load():
    if _cache["tried"]:
        return
    _cache["tried"] = True
    missing = []
    try:
        import torch
        from torchvision import models
    except Exception:
        missing.append("PyTorch is not installed (pip install torch torchvision).")
        _cache["error"] = missing
        return
    if not config.MODEL_PATH.exists():
        missing.append(f"Trained weights not found at {config.MODEL_PATH}. "
                       "Train them with scripts/train_mobilenetv2.py (see docs/MODEL.md).")
        _cache["error"] = missing
        return
    try:
        m = models.mobilenet_v2(weights=None)
        m.classifier[1] = torch.nn.Linear(m.last_channel, len(CLASS_ORDER))
        m.load_state_dict(torch.load(config.MODEL_PATH, map_location="cpu"))
        m.eval()
        _cache["model"] = m
        _cache["version"] = "mobilenetv2-" + hashlib.sha256(config.MODEL_PATH.read_bytes()).hexdigest()[:10]
    except Exception as e:                      # wrong file, wrong classes, corrupt download...
        _cache["error"] = [f"The weights file could not be loaded: {e}"]


def status() -> dict:
    _load()
    ok = _cache["model"] is not None
    return {
        "available": ok,
        "backend": "mobilenetv2" if ok else None,
        "model_version": _cache["version"],
        "classes": CLASS_ORDER,
        "missing": [] if ok else _cache["error"],
    }


def predict(img) -> dict:
    """img: BGR image (OpenCV). Returns {probs, top, confidence, model_version}."""
    _load()
    model = _cache["model"]
    if model is None:
        raise ModelUnavailable(_cache["error"])
    import torch
    x = torch.from_numpy(preprocess(img)).permute(2, 0, 1).unsqueeze(0)
    with torch.no_grad():
        probs = torch.softmax(model(x), dim=1)[0].numpy()
    order = np.argsort(-probs)
    return {
        "probs": {CLASS_ORDER[i]: round(float(probs[i]), 4) for i in order},
        "top": CLASS_ORDER[int(order[0])],
        "confidence": round(float(probs[order[0]]), 4),
        "model_version": _cache["version"],
    }
