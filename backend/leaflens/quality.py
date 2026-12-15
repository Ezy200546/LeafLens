"""M1 - Image intake: validate quality before any prediction (FR-02)."""
import cv2
import numpy as np

from . import config


def decode(data: bytes):
    arr = np.frombuffer(data, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def check_quality(img) -> dict:
    """Return {ok, issues[], metrics{}} for a BGR image (or None if undecodable)."""
    if img is None:
        return {"ok": False, "issues": ["The file is not a readable image."], "metrics": {}}

    h, w = img.shape[:2]
    issues = []
    if min(h, w) < config.MIN_SIDE_PX:
        issues.append(f"Image is too small ({w}x{h}). Move closer or use a higher resolution.")

    scale = 512 / max(h, w)
    small = cv2.resize(img, (int(w * scale), int(h * scale))) if scale < 1 else img
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    bright = float(gray.mean())

    if sharp < config.MIN_SHARPNESS:
        issues.append("Image is blurry. Hold the phone steady and tap to focus on the leaf.")
    if bright < config.MIN_BRIGHT:
        issues.append("Image is too dark. Take the photo in daylight.")
    if bright > config.MAX_BRIGHT:
        issues.append("Image is overexposed (too bright). Avoid direct sun glare on the leaf.")

    return {
        "ok": not issues,
        "issues": issues,
        "metrics": {"width": w, "height": h, "sharpness": round(sharp, 1), "brightness": round(bright, 1)},
    }


def preprocess(img, size: int = 224):
    """Resize + normalise to what MobileNetV2 expects (RGB float32, ImageNet stats)."""
    rgb = cv2.cvtColor(cv2.resize(img, (size, size)), cv2.COLOR_BGR2RGB).astype("float32") / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype="float32")
    std = np.array([0.229, 0.224, 0.225], dtype="float32")
    return (rgb - mean) / std
