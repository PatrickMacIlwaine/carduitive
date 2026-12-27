"""
Unit tests for app.config_validation.validate_config.

Pure-function tests: no server, database, or game instance needed.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from app.config_validation import validate_config


def assert_valid(config):
    # Returns None and does not mutate the input on success.
    snapshot = dict(config)
    assert validate_config(config) is None
    assert config == snapshot


def assert_invalid(config, key):
    with pytest.raises(ValueError, match=key):
        validate_config(config)


# ---------------------------------------------------------------------------
# Valid values: every known key, individually
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("value", ["forgiving", "hardcore"])
def test_failure_mode_valid(value):
    assert_valid({"failure_mode": value})


@pytest.mark.parametrize("value", [True, False])
def test_cards_sorted_valid(value):
    assert_valid({"cards_sorted": value})


@pytest.mark.parametrize("value", [None, 5, 10, 15])
def test_timer_seconds_valid(value):
    assert_valid({"timer_seconds": value})


@pytest.mark.parametrize("value", ["ascending", "descending"])
def test_direction_valid(value):
    assert_valid({"direction": value})


@pytest.mark.parametrize("value", [0, 1, 2, 10])
def test_mistakes_allowed_valid(value):
    assert_valid({"mistakes_allowed": value})


@pytest.mark.parametrize("value", [None, 1, 4, 100])
def test_flip_every_valid(value):
    assert_valid({"flip_every": value})


@pytest.mark.parametrize("value", [None, 1, 10, 100])
def test_chain_gap_valid(value):
    assert_valid({"chain_gap": value})


@pytest.mark.parametrize("value", [True, False])
def test_golden_card_valid(value):
    assert_valid({"golden_card": value})


@pytest.mark.parametrize("value", [True, False])
def test_snake_valid(value):
    assert_valid({"snake": value})


@pytest.mark.parametrize("key", ["parity_mode", "chaos", "random_direction"])
@pytest.mark.parametrize("value", [True, False])
def test_strict_bools_valid(key, value):
    assert_valid({key: value})


@pytest.mark.parametrize("value", [0, 1, 2, 50, 100])
def test_traps_per_level_valid(value):
    assert_valid({"traps_per_level": value})


@pytest.mark.parametrize(
    "value", ["all", "odd", "even", "prime", "fibonacci"]
)
def test_filter_mode_valid(value):
    assert_valid({"filter_mode": value})


@pytest.mark.parametrize(
    "key", ["starting_level", "cards_per_player_per_level", "deck_size"]
)
@pytest.mark.parametrize("value", [1, 2, 52, 100])
def test_positive_ints_valid(key, value):
    assert_valid({key: value})


# ---------------------------------------------------------------------------
# Invalid values: every known key
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value", ["easy", "Forgiving", "", None, 1, True]
)
def test_failure_mode_invalid(value):
    assert_invalid({"failure_mode": value}, "failure_mode")


@pytest.mark.parametrize("value", [1, 0, "true", None, 1.0])
def test_cards_sorted_invalid(value):
    assert_invalid({"cards_sorted": value}, "cards_sorted")


@pytest.mark.parametrize("value", [7, 0, 20, 5.0, "5", True, False])
def test_timer_seconds_invalid(value):
    assert_invalid({"timer_seconds": value}, "timer_seconds")


@pytest.mark.parametrize("value", ["up", "ascending ", "", None, 1, True])
def test_direction_invalid(value):
    assert_invalid({"direction": value}, "direction")


@pytest.mark.parametrize("value", [-1, True, False, "1", 1.5, None])
def test_mistakes_allowed_invalid(value):
    assert_invalid({"mistakes_allowed": value}, "mistakes_allowed")


@pytest.mark.parametrize("value", [0, -1, 2.5, True, "4", "None"])
def test_flip_every_invalid(value):
    assert_invalid({"flip_every": value}, "flip_every")


@pytest.mark.parametrize("value", [0, -1, True, False, "10", 1.5, 10.0])
def test_chain_gap_invalid(value):
    assert_invalid({"chain_gap": value}, "chain_gap")


@pytest.mark.parametrize("value", [1, 0, "yes", "no", None, 1.0])
def test_golden_card_invalid(value):
    assert_invalid({"golden_card": value}, "golden_card")


@pytest.mark.parametrize("value", [1, 0, "yes", "no", None, 1.0])
def test_snake_invalid(value):
    assert_invalid({"snake": value}, "snake")


def test_snake_with_chain_gap_invalid():
    assert_invalid({"snake": True, "chain_gap": 5}, "snake")


def test_snake_false_with_chain_gap_valid():
    assert_valid({"snake": False, "chain_gap": 5})


def test_snake_with_chain_gap_none_valid():
    assert_valid({"snake": True, "chain_gap": None})


@pytest.mark.parametrize("value", ["yes", 1, 0, None, "true"])
def test_parity_mode_invalid(value):
    assert_invalid({"parity_mode": value}, "parity_mode")


@pytest.mark.parametrize("value", [-1, 101, True, False, 2.5, "2", None])
def test_traps_per_level_invalid(value):
    assert_invalid({"traps_per_level": value}, "traps_per_level")


@pytest.mark.parametrize("value", ["square", "ALL", "", None, 1, True])
def test_filter_mode_invalid(value):
    assert_invalid({"filter_mode": value}, "filter_mode")


@pytest.mark.parametrize("value", [1, 0, "yes", None])
def test_chaos_invalid(value):
    assert_invalid({"chaos": value}, "chaos")


@pytest.mark.parametrize("value", [1, 0, "no", None])
def test_random_direction_invalid(value):
    assert_invalid({"random_direction": value}, "random_direction")


@pytest.mark.parametrize("value", [0, -1, True, "1", 1.5, None])
def test_starting_level_invalid(value):
    assert_invalid({"starting_level": value}, "starting_level")


@pytest.mark.parametrize("value", [0, -1, True, "1", 1.5])
def test_cards_per_player_per_level_invalid(value):
    assert_invalid({"cards_per_player_per_level": value}, "cards_per_player_per_level")


@pytest.mark.parametrize("value", [0, -5, True, "100", 2.5])
def test_deck_size_invalid(value):
    assert_invalid({"deck_size": value}, "deck_size")


def test_non_dict_config_rejected():
    with pytest.raises(ValueError):
        validate_config(None)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        validate_config(["direction", "ascending"])  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Unknown keys, empty config, and full configs
# ---------------------------------------------------------------------------

def test_empty_dict_accepted():
    assert_valid({})


def test_unknown_keys_ignored():
    assert_valid({"jokers_per_level": 3, "legacy_setting": "anything", "x": None})


def test_unknown_keys_ignored_alongside_valid_known_keys():
    assert_valid(
        {
            "direction": "descending",
            "jokers_per_level": 2,
            "some_future_setting": {"nested": True},
        }
    )


def test_invalid_known_key_still_rejected_with_unknown_keys_present():
    assert_invalid(
        {"jokers_per_level": 1, "direction": "sideways"}, "direction"
    )


def test_full_preset_style_config_validates():
    # Shape sent by the frontend presets (GameSettingsModal), plus the
    # DEFAULT_CONFIG keys a full config may carry.
    assert_valid(
        {
            "failure_mode": "hardcore",
            "cards_sorted": True,
            "timer_seconds": 15,
            "direction": "descending",
            "mistakes_allowed": 1,
            "flip_every": 4,
            "parity_mode": True,
            "traps_per_level": 2,
            "filter_mode": "prime",
            "chaos": True,
            "random_direction": True,
            "starting_level": 1,
            "cards_per_player_per_level": 1,
            "deck_size": 100,
        }
    )


def test_minimal_preset_style_config_validates():
    # The "Classic" frontend preset, without failure_mode.
    assert_valid(
        {
            "cards_sorted": True,
            "timer_seconds": None,
            "direction": "ascending",
            "mistakes_allowed": 0,
            "flip_every": None,
            "parity_mode": False,
            "traps_per_level": 0,
            "filter_mode": "all",
            "chaos": False,
            "random_direction": False,
        }
    )


def test_one_invalid_value_in_full_config_rejected():
    assert_invalid(
        {
            "failure_mode": "forgiving",
            "cards_sorted": True,
            "timer_seconds": None,
            "direction": "ascending",
            "mistakes_allowed": 0,
            "flip_every": None,
            "parity_mode": False,
            "traps_per_level": 0,
            "filter_mode": "square",
            "chaos": False,
            "random_direction": False,
        },
        "filter_mode",
    )
