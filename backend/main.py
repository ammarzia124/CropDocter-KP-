"""Start from the repo root:  uvicorn backend.main:app"""
from backend.factory import create_app
from backend.settings import load_settings

app = create_app(load_settings())
