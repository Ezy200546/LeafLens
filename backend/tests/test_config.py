"""Settings loading: Windows-saved .env files, blank values, and the signing secret. No database needed."""
import pytest

from leaflens import config


@pytest.fixture(scope="session", autouse=True)
def _guard():                        # override conftest: no database here
    yield


@pytest.fixture(autouse=True)
def isolated():
    yield


def load(tmp_path, monkeypatch, data: bytes, keys=("DATABASE_URL", "LEAFLENS_SECRET")):
    for k in keys:
        monkeypatch.delenv(k, raising=False)
    f = tmp_path / ".env"
    f.write_bytes(data)
    config._load_dotenv(f)
    import os
    return {k: os.environ.get(k) for k in keys}


def test_env_file_lives_in_backend_folder():
    assert config.ENV_FILE == config.BASE_DIR / ".env" and config.BASE_DIR.name == "backend"


def test_plain_utf8(tmp_path, monkeypatch):
    got = load(tmp_path, monkeypatch, b"# comment\nDATABASE_URL=postgresql://u:p@127.0.0.1:5433/leaflens\n")
    assert got["DATABASE_URL"] == "postgresql://u:p@127.0.0.1:5433/leaflens"


def test_windows_utf8_bom_does_not_hide_the_first_key(tmp_path, monkeypatch):
    got = load(tmp_path, monkeypatch, b"\xef\xbb\xbfDATABASE_URL=postgresql://x/y\r\nLEAFLENS_SECRET=" + b"s" * 20 + b"\r\n")
    assert got["DATABASE_URL"] == "postgresql://x/y" and got["LEAFLENS_SECRET"] == "s" * 20


def test_utf16_file_saved_by_powershell(tmp_path, monkeypatch):
    got = load(tmp_path, monkeypatch, "DATABASE_URL=postgresql://x/y\r\n".encode("utf-16"))
    assert got["DATABASE_URL"] == "postgresql://x/y"


def test_quotes_are_removed_and_real_environment_wins(tmp_path, monkeypatch):
    for k in ("DATABASE_URL", "LEAFLENS_SECRET"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("LEAFLENS_SECRET", "from-environment-value-123")
    f = tmp_path / ".env"
    f.write_text('DATABASE_URL="postgresql://q/q"\nLEAFLENS_SECRET=from-file-value-12345\n')
    config._load_dotenv(f)
    import os
    assert os.environ["DATABASE_URL"] == "postgresql://q/q"
    assert os.environ["LEAFLENS_SECRET"] == "from-environment-value-123"


def test_blank_values_are_ignored(tmp_path, monkeypatch):
    got = load(tmp_path, monkeypatch, b"DATABASE_URL=\nLEAFLENS_SECRET=   \n")
    assert got == {"DATABASE_URL": None, "LEAFLENS_SECRET": None}


def test_secret_can_never_be_empty():
    assert config.clean_secret(None) == config.DEV_SECRET
    assert config.clean_secret("") == config.DEV_SECRET
    assert config.clean_secret("   ") == config.DEV_SECRET
    assert config.clean_secret("  " + "k" * 32 + " ") == "k" * 32
    assert config.SECRET
    with pytest.raises(RuntimeError, match="too short"):
        config.clean_secret("abc")


def test_missing_database_url_message_names_the_file(monkeypatch):
    from leaflens import db
    monkeypatch.setattr(config, "DATABASE_URL", None)
    with pytest.raises(RuntimeError) as e:
        db.connect()
    assert str(config.ENV_FILE) in str(e.value) and ".env.example" in str(e.value)
