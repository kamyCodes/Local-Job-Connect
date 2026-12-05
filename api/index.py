"""Vercel serverless entrypoint.

Mirrors run.py: the repo root and backend/ are added to sys.path so the app's
top-level imports (``from extensions import db`` and friends) resolve, then the
same Flask app object is exported.
"""

import os
import sys

base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, base_dir)
sys.path.insert(0, os.path.join(base_dir, 'backend'))

from app import app  # noqa: E402  (path setup must run first)
