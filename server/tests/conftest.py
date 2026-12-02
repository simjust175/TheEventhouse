import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import db
from fastapi.testclient import TestClient

PASSWORD = 'A_Temporary_Private_Test_Password_1234!'


def make_client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, 'DB_PATH', tmp_path / 'test.sqlite3')
    monkeypatch.setenv('TEH_UPLOADS', str(tmp_path / 'uploads'))
    monkeypatch.setenv('TEH_ADMIN_USERNAME', 'owner')
    monkeypatch.setenv('TEH_ADMIN_PASSWORD', PASSWORD)
    monkeypatch.setenv('TEH_SEED_DEMO', '0')
    monkeypatch.setenv('TEH_MIN_FILL_SECONDS', '0')
    monkeypatch.delenv('TEH_PUBLIC_ORIGINS', raising=False)
    monkeypatch.delenv('TEH_SECRET_KEY', raising=False)
    from app import app
    with TestClient(app) as c:
        yield c
