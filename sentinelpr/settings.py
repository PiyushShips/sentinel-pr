"""Load the model, the limits and the prices from settings.toml."""

import tomllib
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt

SETTINGS_FILE = Path(__file__).with_name("settings.toml")


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Model(_Section):
    name: str = Field(min_length=1)
    effort: Literal["none", "low", "medium", "high", "xhigh", "max"]


class Limits(_Section):
    max_changed_lines: PositiveInt
    max_characters: PositiveInt
    max_output_tokens: PositiveInt
    max_tries: PositiveInt
    timeout_seconds: PositiveInt
    max_findings: PositiveInt


class LoopLimits(_Section):
    """How much one review or one fix may read and use, all steps together."""

    max_steps: PositiveInt
    max_tool_calls: PositiveInt
    max_lines_per_read: PositiveInt
    max_lines_per_search: PositiveInt
    max_result_characters: PositiveInt
    max_input_tokens: PositiveInt
    max_output_tokens: PositiveInt
    max_repeats: PositiveInt
    max_seconds: PositiveInt


class Tools(LoopLimits):
    """Whether the agent can read other files in a review, and how much (004 R6)."""

    enabled: bool


class Fix(LoopLimits):
    """How often the agent may try, and how large a patch may be (005 R2, R9)."""

    max_tries: PositiveInt
    max_changed_files: PositiveInt
    max_changed_lines: PositiveInt
    max_test_lines: PositiveInt


class Prices(_Section):
    """US dollars per 1 million tokens."""

    checked_on: date
    input: Decimal = Field(ge=0)
    cached_input: Decimal = Field(ge=0)
    cache_write: Decimal = Field(ge=0)
    output: Decimal = Field(ge=0)


class Settings(_Section):
    model: Model
    limits: Limits
    tools: Tools
    fix: Fix
    prices: Prices


def load_settings(path: Path = SETTINGS_FILE) -> Settings:
    """Read the settings. A missing, unknown or wrong value is an error."""
    # Decimal keeps prices exact, which a float such as 0.1 is not.
    data = tomllib.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)
    return Settings.model_validate(data)
