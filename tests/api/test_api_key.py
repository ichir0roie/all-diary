"""API の合言葉(`DIARY_API_KEYS`)。環境変数にはハッシュだけを置き、届いた鍵のハッシュと比べる。"""
import hashlib

import pytest
from fastapi.testclient import TestClient

from gui.api import app as api
from gui.api.app import _caller, _parse_api_keys

KEY = "0123456789abcdef" * 4
DIGEST = hashlib.sha256(KEY.encode()).hexdigest()


def test_hashed_key():
    keys = _parse_api_keys(f"gui=sha256:{DIGEST.upper()}")

    assert (_caller(KEY, keys), _caller("違う鍵", keys), _caller("", keys)) == ("gui", None, None)


def test_plain_key_still_read():
    keys = _parse_api_keys(f"gui={KEY}, other=sha256:{'0' * 64}")

    assert keys == {"gui": DIGEST, "other": "0" * 64}
    assert _caller(KEY, keys) == "gui"


def test_hash_given_as_key_is_rejected():
    keys = _parse_api_keys(f"gui=sha256:{DIGEST}")

    assert _caller(DIGEST, keys) is None
    assert _caller(f"sha256:{DIGEST}", keys) is None


@pytest.mark.parametrize("raw", ["gui", "gui=", "=x", "gui=sha256:abc", f"gui=sha256:{'g' * 64}"])
def test_bad_keys(raw):
    with pytest.raises(ValueError):
        _parse_api_keys(raw)


def test_reminder_key_only_opens_internal_paths(monkeypatch):
    monkeypatch.setattr(api, "_API_KEYS", _parse_api_keys("gui=for-gui,reminder=for-reminder"))
    client = TestClient(api.app)

    def status(method: str, path: str, key: str) -> int:
        return client.request(method, path, json={"endpoints": []} if method == "POST" else None,
                              headers={"x-diary-api-key": key, "x-diary-user": "test"}).status_code

    assert status("GET", "/api/tags", "for-gui") == 200
    assert status("GET", "/api/tags", "for-reminder") == 403
    assert status("POST", "/internal/reminders/forget", "for-reminder") == 200
    assert status("POST", "/internal/reminders/forget", "for-gui") == 403
    assert status("POST", "/internal/reminders/forget", "") == 401
