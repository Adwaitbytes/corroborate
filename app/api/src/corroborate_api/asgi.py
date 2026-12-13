"""ASGI app built from the environment; imported by uvicorn, never by tests."""

import logging

from corroborate_api.main import create_app
from corroborate_api.settings import Settings
from corroborate_api.wiring import build_services

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

_settings = Settings.from_env()
app = create_app(_settings, build_services(_settings))
