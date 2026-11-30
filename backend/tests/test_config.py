from pathlib import Path

import pytest
from pydantic import SecretStr

from app.config import Settings


def test_local_env_credentials_override_inherited_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=file-test-key\nGEMINI_MODEL=file-test-model\n", encoding="utf-8")
    monkeypatch.setenv("OPENAI_API_KEY", "inherited-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "inherited-test-model")
    config = Settings(_env_file=env_file)
    assert config.openai_api_key.get_secret_value() == "file-test-key"
    assert config.gemini_model == "file-test-model"


def test_constructor_overrides_still_win_and_environment_is_a_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=file-test-key\n", encoding="utf-8")
    monkeypatch.setenv("OPENAI_API_KEY", "inherited-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "inherited-test-model")
    config = Settings(_env_file=env_file, openai_api_key=SecretStr("explicit-test-key"))
    assert config.openai_api_key.get_secret_value() == "explicit-test-key"
    assert config.gemini_model == "inherited-test-model"
    assert Settings(_env_file=None).openai_api_key.get_secret_value() == "inherited-test-key"
