"""NVDA 確認用の開発サーバー設定。実 DB の「コピー」と番号保全記録の「コピー」を使う。

    $env:CHECK_DB_PATH = "C:\\work\\nvda-check\\verify.sqlite3"            # db.sqlite3 のコピー
    $env:CHECK_LEDGER_PATH = "C:\\work\\nvda-check\\numbering-ledger.json"  # .local\\numbering-ledger.json のコピー
    $env:PYTHONPATH = "scripts\\nvda_check"
    $env:DJANGO_SETTINGS_MODULE = "verify_settings"
    python manage.py runserver 127.0.0.1:8765 --noreload

プロジェクトの db.sqlite3 や本物の番号保全記録を指定した場合は起動しない。
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from config.settings import *  # noqa: F401,F403
from config.settings import BASE_DIR, DATABASES

_db = Path(os.environ.get("CHECK_DB_PATH", "")).resolve() if os.environ.get("CHECK_DB_PATH") else None
_ledger = Path(os.environ.get("CHECK_LEDGER_PATH", "")).resolve() if os.environ.get("CHECK_LEDGER_PATH") else None

if _db is None or _ledger is None:
    raise ImproperlyConfigured("CHECK_DB_PATH と CHECK_LEDGER_PATH に、DB と番号保全記録のコピーを指定してください。")
if _db == (BASE_DIR / "db.sqlite3").resolve() or _ledger == (BASE_DIR / ".local" / "numbering-ledger.json").resolve():
    raise ImproperlyConfigured("実 DB・本物の番号保全記録には実行できません。コピーを指定してください。")

DATABASES["default"]["NAME"] = _db
NUMBERING_LEDGER_PATH = _ledger
DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
