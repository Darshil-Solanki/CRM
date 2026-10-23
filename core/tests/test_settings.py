"""Settings come from the environment and a .env file, defaulting to development."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SETTINGS_VARS = ("DJANGO_DEBUG", "DJANGO_SECRET_KEY", "DJANGO_ALLOWED_HOSTS", "DJANGO_HTTPS")


def load_settings(env_file, **env):
    """Import the settings in a fresh interpreter and print a few values."""
    environment = {k: v for k, v in os.environ.items() if k not in SETTINGS_VARS}
    environment.update(env, DJANGO_ENV_FILE=str(env_file))
    code = (
        "from crm import settings as s;"
        "print(s.DEBUG, s.SECRET_KEY.startswith('dev-only'), ','.join(s.ALLOWED_HOSTS))"
    )
    return subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, env=environment, capture_output=True, text=True
    )


def test_development_mode_by_default(tmp_path):
    result = load_settings(tmp_path / "missing.env")
    assert result.stdout.split() == ["True", "True"]


def test_env_file_switches_to_production(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DJANGO_DEBUG=0\nDJANGO_SECRET_KEY=from-the-env-file\nDJANGO_ALLOWED_HOSTS=crm.example.com\n"
    )
    result = load_settings(env_file)
    assert result.stdout.split() == ["False", "False", "crm.example.com"]


def test_real_environment_beats_env_file(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("DJANGO_DEBUG=0\n")
    result = load_settings(env_file, DJANGO_DEBUG="1")
    assert result.stdout.split()[0] == "True"


def test_production_requires_a_secret_key(tmp_path):
    result = load_settings(tmp_path / "missing.env", DJANGO_DEBUG="0")
    assert result.returncode != 0
    assert "DJANGO_SECRET_KEY must be set" in result.stderr
