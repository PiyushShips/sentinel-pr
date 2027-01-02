"""The settings file is complete and matches the specs (001 R10, R11, 004 R6, 005 R9)."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from sentinelpr.settings import SETTINGS_FILE, load_settings


def test_the_settings_match_the_spec():
    settings = load_settings()
    assert (settings.model.name, settings.model.effort) == ("gpt-6-luna", "medium")
    assert settings.limits.model_dump() == {
        "max_changed_lines": 500,
        "max_characters": 100_000,
        "max_output_tokens": 25_000,
        "max_tries": 2,
        "timeout_seconds": 120,
        "max_findings": 10,
    }
    assert settings.tools.model_dump() == {
        "enabled": True,
        "max_steps": 8,
        "max_tool_calls": 12,
        "max_lines_per_read": 300,
        "max_lines_per_search": 50,
        "max_result_characters": 60_000,
        "max_input_tokens": 200_000,
        "max_output_tokens": 50_000,
        "max_repeats": 2,
        "max_seconds": 300,
    }
    assert settings.fix.model_dump() == {
        "max_tries": 3,
        "max_changed_files": 3,
        "max_changed_lines": 50,
        "max_test_lines": 80,
        "max_steps": 12,
        "max_tool_calls": 12,
        "max_lines_per_read": 300,
        "max_lines_per_search": 50,
        "max_result_characters": 80_000,
        "max_input_tokens": 300_000,
        "max_output_tokens": 75_000,
        "max_repeats": 2,
        "max_seconds": 600,
    }
    assert settings.prices.input == Decimal("0.10")
    assert settings.prices.output == Decimal("0.50")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("max_tries = 2\n", ""),
        ("max_tries = 2", "max_tries = 0"),
        ("max_tries = 2", "max_tries = 2\nmax_trys = 3"),
        ('effort = "medium"', 'effort = "huge"'),
        ("max_steps = 8", "max_steps = 0"),
        ("enabled = true\n", ""),
        ("output = 0.50", "output = -1.0"),
    ],
)
def test_wrong_settings_are_refused(tmp_path, old, new):
    text = SETTINGS_FILE.read_text()
    assert old in text
    (tmp_path / "settings.toml").write_text(text.replace(old, new))
    with pytest.raises(ValidationError):
        load_settings(tmp_path / "settings.toml")
