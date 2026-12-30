"""Validation for Classic game configuration at the API boundary.

``validate_config`` is a pure, stdlib-only function: it takes a config
dict and either returns ``None`` or raises ``ValueError`` with a
user-readable message naming the offending key. It has no side effects
and does not mutate its input.

Only the keys listed here are validated, and only when present. Missing
keys fall back to ``ClassicCarduitive.DEFAULT_CONFIG`` in
``app/games/classic.py`` when the game starts.

Unknown keys are deliberately *ignored* (not rejected). Saved or legacy
configs may carry extras -- e.g. an old ``jokers_per_level`` -- and
``start_game`` already tolerates them by merging the supplied config
over its defaults. Rejecting them here would break clients that round
-trip a previously stored config.

The rules mirror what ``ClassicCarduitive.start_game`` accepts, with a
few intentional tightenings at the boundary:

- ``bool`` is rejected wherever an ``int`` is required. ``bool`` is a
  subclass of ``int`` in Python, so ``start_game``'s
  ``isinstance(mistakes_allowed, int)`` check would accept ``True`` as
  ``1``; the API should not.
- ``failure_mode``, ``cards_sorted`` and ``timer_seconds`` are checked
  here even though ``start_game`` only compares or truth-tests them.
- ``traps_per_level`` is capped at 100 here. ``start_game`` applies the
  exact "no more than the cards dealt" bound, which depends on the
  player count and level and cannot be known when a config is edited.
"""

from typing import Any

FAILURE_MODES = ("forgiving", "hardcore")
TIMER_SECONDS = (None, 5, 10, 15)
DIRECTIONS = ("ascending", "descending")
FILTER_MODES = ("all", "odd", "even", "prime", "fibonacci")

# Largest trap count accepted at the API boundary. start_game further
# rejects any value above the number of cards actually dealt.
MAX_TRAPS_PER_LEVEL = 100


def _is_int(value: Any) -> bool:
    """True for genuine ints; ``bool`` (an int subclass) is excluded."""
    return isinstance(value, int) and not isinstance(value, bool)


def _require_enum(config: dict, key: str, allowed: tuple) -> None:
    value = config[key]
    if value not in allowed:
        raise ValueError(
            f"Invalid {key}: {value!r}. Must be one of {list(allowed)}"
        )


def _require_bool(config: dict, key: str) -> None:
    if not isinstance(config[key], bool):
        raise ValueError(f"Invalid {key}: {config[key]!r}. Must be a boolean")


def _require_int_at_least(config: dict, key: str, minimum: int) -> None:
    value = config[key]
    if not _is_int(value) or value < minimum:
        raise ValueError(
            f"Invalid {key}: {value!r}. Must be an integer >= {minimum}"
        )


def validate_config(config: dict) -> None:
    """Validate the known Classic config keys present in ``config``.

    Raises ``ValueError`` with a clear, user-readable message on the
    first invalid value found. Unknown keys are ignored.
    """
    if not isinstance(config, dict):
        raise ValueError(f"Invalid config: {config!r}. Must be an object")

    if "failure_mode" in config:
        _require_enum(config, "failure_mode", FAILURE_MODES)

    if "cards_sorted" in config:
        _require_bool(config, "cards_sorted")

    if "timer_seconds" in config:
        value = config["timer_seconds"]
        # `value not in TIMER_SECONDS` alone would accept 5.0 (== 5),
        # so require a genuine int (or None) as well as membership.
        if value is not None and not _is_int(value):
            raise ValueError(
                f"Invalid timer_seconds: {value!r}. "
                f"Must be one of {list(TIMER_SECONDS)}"
            )
        if value not in TIMER_SECONDS:
            raise ValueError(
                f"Invalid timer_seconds: {value!r}. "
                f"Must be one of {list(TIMER_SECONDS)}"
            )

    if "direction" in config:
        _require_enum(config, "direction", DIRECTIONS)

    if "mistakes_allowed" in config:
        _require_int_at_least(config, "mistakes_allowed", 0)

    if "flip_every" in config:
        value = config["flip_every"]
        if value is not None and (not _is_int(value) or value < 1):
            raise ValueError(
                f"Invalid flip_every: {value!r}. "
                "Must be None or an integer >= 1"
            )

    if "parity_mode" in config:
        _require_bool(config, "parity_mode")

    if "zigzag" in config:
        _require_bool(config, "zigzag")

    if "median_mode" in config:
        _require_bool(config, "median_mode")

    if config.get("zigzag") and config.get("median_mode"):
        raise ValueError(
            "Invalid zigzag/median_mode: zigzag and median_mode "
            "cannot both be enabled"
        )

    if "traps_per_level" in config:
        value = config["traps_per_level"]
        if not _is_int(value) or not 0 <= value <= MAX_TRAPS_PER_LEVEL:
            raise ValueError(
                f"Invalid traps_per_level: {value!r}. "
                f"Must be an integer between 0 and {MAX_TRAPS_PER_LEVEL}"
            )

    if "filter_mode" in config:
        _require_enum(config, "filter_mode", FILTER_MODES)

    if "chaos" in config:
        _require_bool(config, "chaos")

    if "random_direction" in config:
        _require_bool(config, "random_direction")

    if "snake" in config:
        _require_bool(config, "snake")

    if "chain_gap" in config:
        value = config["chain_gap"]
        if value is not None and (not _is_int(value) or value < 1):
            raise ValueError(
                f"Invalid chain_gap: {value!r}. "
                "Must be None or an integer >= 1"
            )

    if config.get("snake") is True and config.get("chain_gap") is not None:
        raise ValueError(
            "Invalid snake/chain_gap: snake and chain_gap cannot both be enabled"
        )

    for flag in ("runner_up", "parity_flip", "ghost_median"):
        if flag in config:
            _require_bool(config, flag)

    enabled_new_modes = [
        flag for flag in ("runner_up", "parity_flip", "ghost_median")
        if config.get(flag) is True
    ]
    if len(enabled_new_modes) > 1:
        raise ValueError(
            "Invalid runner_up/parity_flip/ghost_median: "
            "runner_up, parity_flip and ghost_median cannot be combined"
        )
    if enabled_new_modes:
        enabled_mode = enabled_new_modes[0]
        for forbidden in ("median_mode", "zigzag", "snake", "chaos", "parity_mode"):
            if config.get(forbidden) is True:
                raise ValueError(
                    f"Invalid {enabled_mode}/{forbidden}: "
                    f"{enabled_mode} cannot be combined with {forbidden}"
                )
        if config.get("chain_gap") is not None:
            raise ValueError(
                f"Invalid {enabled_mode}/chain_gap: "
                f"{enabled_mode} cannot be combined with chain_gap"
            )
        if config.get("filter_mode", "all") != "all":
            raise ValueError(
                f"Invalid {enabled_mode}/filter_mode: "
                f"{enabled_mode} cannot be combined with filter_mode"
            )

    if "golden_card" in config:
        _require_bool(config, "golden_card")

    if "starting_level" in config:
        _require_int_at_least(config, "starting_level", 1)

    if "cards_per_player_per_level" in config:
        _require_int_at_least(config, "cards_per_player_per_level", 1)

    if "deck_size" in config:
        _require_int_at_least(config, "deck_size", 1)
