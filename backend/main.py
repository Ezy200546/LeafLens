"""Entry point:  uvicorn main:app --host 0.0.0.0 --port 8000

The real application lives in the `leaflens` package (leaflens/app.py).
"""
from leaflens.app import app  # noqa: F401
