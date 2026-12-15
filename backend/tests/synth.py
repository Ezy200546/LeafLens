"""Synthetic leaf images for tests and demos (no dataset needed)."""
import cv2
import numpy as np


def hsv(h, s, v):
    return tuple(int(x) for x in cv2.cvtColor(np.uint8([[[h, s, v]]]), cv2.COLOR_HSV2BGR)[0, 0])


def _leaf(w=480, h=480, seed=0):
    rng = np.random.default_rng(seed)
    img = np.zeros((h, w, 3), np.uint8)
    img[:] = hsv(60, 170, 150)
    # leaf veins / texture so the image is sharp enough to pass quality checks
    for x in range(0, w, 16):
        cv2.line(img, (x, 0), (x + int(rng.integers(-6, 6)), h), hsv(60, 150, 120), 1)
    noise = rng.integers(-12, 12, img.shape, dtype=np.int16)
    return np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)


def healthy(seed=0):
    return _leaf(seed=seed)


def brown_spot(seed=1):
    img, rng = _leaf(seed=seed), np.random.default_rng(seed)
    for _ in range(40):
        c = (int(rng.integers(30, 450)), int(rng.integers(30, 450)))
        cv2.ellipse(img, c, (7, 5), int(rng.integers(0, 180)), 0, 360, hsv(12, 200, 110), -1)
    return img


def blast(seed=2):
    img, rng = _leaf(seed=seed), np.random.default_rng(seed)
    for _ in range(6):
        c = (int(rng.integers(60, 420)), int(rng.integers(60, 420)))
        cv2.ellipse(img, c, (34, 12), int(rng.integers(0, 180)), 0, 360, hsv(12, 190, 100), -1)
        cv2.ellipse(img, c, (26, 6), 0 if False else int(rng.integers(0, 1)), 0, 360, hsv(0, 12, 200), -1)
    return img


def bacterial_blight(seed=3):
    img = _leaf(seed=seed)
    pts = np.array([[0, 0], [480, 0], [480, 150], [300, 240], [0, 210]], np.int32)
    cv2.fillPoly(img, [pts], hsv(26, 150, 200))
    return img


def blurry(seed=0):
    return cv2.GaussianBlur(_leaf(seed=seed), (51, 51), 0)


def dark(seed=0):
    return (_leaf(seed=seed) * 0.15).astype(np.uint8)


def jpeg(img) -> bytes:
    return cv2.imencode(".jpg", img)[1].tobytes()


def unclear(seed=5):
    """Mixed symptoms: the placeholder model is unsure, so the case goes to an expert."""
    rng = np.random.default_rng(9)
    img = _leaf(seed=seed)
    for _ in range(15):
        c = (int(rng.integers(30, 450)), int(rng.integers(30, 450)))
        cv2.ellipse(img, c, (7, 5), int(rng.integers(0, 180)), 0, 360, hsv(12, 200, 110), -1)
    cv2.ellipse(img, (100, 300), (30, 10), 20, 0, 360, hsv(0, 12, 200), -1)
    cv2.fillPoly(img, [np.array([[0, 0], [120, 0], [40, 80], [0, 80]], np.int32)], hsv(26, 150, 200))
    return img
