"""Tests for Runner-Up (runner_up), Parity Flip (parity_flip) and
Ghost Median (ghost_median) variants."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from dataclasses import dataclass
from app.games.classic import ClassicCarduitive
from app.games.base import GameStatus
from app.config_validation import validate_config


@dataclass
class MockPlayer:
    id: str
    name: str


PLAYERS = [MockPlayer("p1", "Alice"), MockPlayer("p2", "Bob")]


def _make(config):
    game = ClassicCarduitive("TEST", PLAYERS)
    game.start_game(config)
    return game


def _remaining_cards(game):
    return [card for h in game.player_hands.values() for card in h.cards]


def _set_hands(game, p1_cards, p2_cards):
    """Replace dealt hands with a deterministic setup for precise tests."""
    game.player_hands["p1"].cards = list(p1_cards)
    game.player_hands["p2"].cards = list(p2_cards)


def _owner_for(game, card):
    return next(pid for pid, h in game.player_hands.items() if card in h.cards)


def _play_by_next_expected(game):
    """Play the public next_expected card until the level ends."""
    for _ in range(200):
        if game.status != GameStatus.PLAYING:
            return
        expected = game.get_public_state()["next_expected"]
        assert expected is not None
        assert expected in _remaining_cards(game)
        result = game.handle_action(_owner_for(game, expected), "play", {"card": expected})
        assert "error" not in result, result
    raise AssertionError("Level did not finish within 200 plays")


def _play(game, card):
    result = game.handle_action(_owner_for(game, card), "play", {"card": card})
    assert "error" not in result, result
    return result


class TestRunnerUp:
    def test_first_play_is_second_lowest_not_lowest(self):
        game = _make({"runner_up": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        # Sorted remaining: [10, 15, 20, 25, 30, 35]; second-lowest is 15.
        assert game.get_public_state()["next_expected"] == 15
        assert game.get_public_state()["next_expected"] != min(_remaining_cards(game))

    def test_second_lowest_ignores_direction(self):
        game = _make({"runner_up": True, "direction": "descending"})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 15

    def test_next_expected_after_each_play(self):
        game = _make({"runner_up": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 15
        _play(game, 15)
        # Remaining [10, 20, 25, 30, 35]; second-lowest is 20.
        assert game.get_public_state()["next_expected"] == 20
        _play(game, 20)
        # Remaining [10, 25, 30, 35]; second-lowest is 25.
        assert game.get_public_state()["next_expected"] == 25
        _play(game, 25)
        # Remaining [10, 30, 35]; second-lowest is 30.
        assert game.get_public_state()["next_expected"] == 30

    def test_single_remaining_card_is_required(self):
        game = _make({"runner_up": True})
        _set_hands(game, [42], [])
        assert game.get_public_state()["next_expected"] == 42

    def test_single_remaining_card_after_plays(self):
        game = _make({"runner_up": True})
        _set_hands(game, [10, 20], [30])
        assert game.get_public_state()["next_expected"] == 20
        _play(game, 20)
        assert game.get_public_state()["next_expected"] == 30
        _play(game, 30)
        # Only 10 remains; it must be playable despite being the lowest.
        assert game.get_public_state()["next_expected"] == 10
        _play(game, 10)
        assert game.status == GameStatus.SUCCESS

    def test_completes_level_via_next_expected(self):
        game = _make({"runner_up": True, "starting_level": 4})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_wrong_play_fails(self):
        game = _make({"runner_up": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        # Lowest card is wrong in runner_up: the second-lowest must go first.
        game.handle_action("p1", "play", {"card": 10})
        assert game.status == GameStatus.FAILED


class TestParityFlip:
    def test_first_play_is_lowest(self):
        game = _make({"parity_flip": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 10

    def test_first_play_is_lowest_even_when_descending(self):
        game = _make({"parity_flip": True, "direction": "descending"})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 10

    def test_even_last_requires_highest_odd_last_requires_lowest(self):
        game = _make({"parity_flip": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 10
        _play(game, 10)  # even -> highest remaining
        assert game.get_public_state()["next_expected"] == 35
        _play(game, 35)  # odd -> lowest remaining
        assert game.get_public_state()["next_expected"] == 15
        _play(game, 15)  # odd -> lowest remaining
        assert game.get_public_state()["next_expected"] == 20
        _play(game, 20)  # even -> highest remaining
        assert game.get_public_state()["next_expected"] == 30

    def test_completes_level_via_next_expected(self):
        game = _make({"parity_flip": True, "starting_level": 4})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_wrong_play_fails(self):
        game = _make({"parity_flip": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        game.handle_action("p2", "play", {"card": 35})
        assert game.status == GameStatus.FAILED


class TestGhostMedian:
    def test_first_play_is_lowest(self):
        game = _make({"ghost_median": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 10

    def test_closest_to_lower_median_of_played_after_each_play(self):
        game = _make({"ghost_median": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 10
        _play(game, 10)
        # played [10]; lower median 10; closest remaining is 15.
        assert game.get_public_state()["next_expected"] == 15
        _play(game, 15)
        # played [10, 15]; lower median index (2-1)//2 == 0 -> 10;
        # closest remaining is 20.
        assert game.get_public_state()["next_expected"] == 20
        _play(game, 20)
        # played [10, 15, 20]; lower median 15; closest remaining is 25.
        assert game.get_public_state()["next_expected"] == 25
        _play(game, 25)
        # played [10, 15, 20, 25]; lower median index 1 -> 15;
        # closest remaining is 30.
        assert game.get_public_state()["next_expected"] == 30

    def test_tie_breaks_to_lower_card(self):
        # Seed played_cards directly to isolate the tie-break: legitimate
        # play always leaves every remaining card above the played median,
        # so an equidistant pair cannot arise from a real play sequence.
        # played [10, 20, 30] -> lower median 20; remaining 15 and 25 are
        # both distance 5 from 20, so the lower card (15) wins.
        game = _make({"ghost_median": True})
        _set_hands(game, [15, 25], [40])
        game.played_cards = [10, 20, 30]
        assert game.get_public_state()["next_expected"] == 15

    def test_completes_level_via_next_expected(self):
        game = _make({"ghost_median": True, "starting_level": 4})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_wrong_play_fails(self):
        game = _make({"ghost_median": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        game.handle_action("p2", "play", {"card": 35})
        assert game.status == GameStatus.FAILED


class TestNewModeDefaults:
    def test_all_three_default_off(self):
        game = _make({})
        assert game.config["runner_up"] is False
        assert game.config["parity_flip"] is False
        assert game.config["ghost_median"] is False
        assert game.get_public_state()["next_expected"] == min(_remaining_cards(game))

    @pytest.mark.parametrize(
        "key",
        ["runner_up", "parity_flip", "ghost_median"],
    )
    def test_flag_exposed_in_public_config(self, key):
        assert _make({key: True}).get_public_state()["config"][key] is True


NEW_FLAGS = ["runner_up", "parity_flip", "ghost_median"]

# Each entry is a config that must be rejected when combined with any
# enabled new flag (the forbidden flag itself is switched on here).
FORBIDDEN_COMBINATIONS = [
    ("median_mode", {"median_mode": True}),
    ("zigzag", {"zigzag": True}),
    ("snake", {"snake": True}),
    ("chaos", {"chaos": True}),
    ("chain_gap", {"chain_gap": 10}),
    ("parity_mode", {"parity_mode": True}),
    ("filter_mode", {"filter_mode": "odd"}),
]

NEW_FLAG_PAIRS = [
    ("runner_up+parity_flip", {"runner_up": True, "parity_flip": True}),
    ("runner_up+ghost_median", {"runner_up": True, "ghost_median": True}),
    ("parity_flip+ghost_median", {"parity_flip": True, "ghost_median": True}),
]


class TestNewModeValidation:
    @pytest.mark.parametrize("key", NEW_FLAGS)
    @pytest.mark.parametrize("bad", ["yes", 1, 0, None])
    def test_invalid_flag_rejected_by_start_game(self, key, bad):
        with pytest.raises(ValueError, match=key):
            _make({key: bad})

    @pytest.mark.parametrize("key", NEW_FLAGS)
    @pytest.mark.parametrize("value", [1, 0, "yes", "no", None, 1.0])
    def test_validate_config_rejects_invalid_flag(self, key, value):
        with pytest.raises(ValueError, match=key):
            validate_config({key: value})

    @pytest.mark.parametrize("key", NEW_FLAGS)
    @pytest.mark.parametrize("value", [True, False])
    def test_validate_config_accepts_valid_bools(self, key, value):
        assert validate_config({key: value}) is None

    @pytest.mark.parametrize("key", NEW_FLAGS)
    def test_flag_alone_accepted_by_start_game(self, key):
        game = _make({key: True})
        assert game.config[key] is True
        assert game.status == GameStatus.PLAYING

    @pytest.mark.parametrize("key", NEW_FLAGS)
    def test_flag_alone_accepted_by_validate_config(self, key):
        assert validate_config({key: True}) is None

    @pytest.mark.parametrize("name,other", FORBIDDEN_COMBINATIONS)
    @pytest.mark.parametrize("key", NEW_FLAGS)
    def test_new_flag_with_forbidden_rejected_by_start_game(self, key, name, other):
        with pytest.raises(ValueError):
            _make({key: True, **other})

    @pytest.mark.parametrize("name,other", FORBIDDEN_COMBINATIONS)
    @pytest.mark.parametrize("key", NEW_FLAGS)
    def test_new_flag_with_forbidden_rejected_by_validate_config(self, key, name, other):
        with pytest.raises(ValueError):
            validate_config({key: True, **other})

    @pytest.mark.parametrize("name,config", NEW_FLAG_PAIRS)
    def test_new_flags_together_rejected_by_start_game(self, name, config):
        with pytest.raises(ValueError):
            _make(config)

    @pytest.mark.parametrize("name,config", NEW_FLAG_PAIRS)
    def test_new_flags_together_rejected_by_validate_config(self, name, config):
        with pytest.raises(ValueError):
            validate_config(config)

    def test_new_flag_false_with_forbidden_accepted(self):
        # Only an *enabled* new flag is standalone; False is the default.
        assert validate_config({"runner_up": False, "median_mode": True}) is None
        assert _make({"parity_flip": False, "zigzag": True}).status == GameStatus.PLAYING

    def test_new_flag_with_neutral_flags_accepted(self):
        # Flags outside the forbidden list (e.g. golden_card, flip_every)
        # do not block a new mode.
        game = _make({"runner_up": True, "golden_card": True, "flip_every": 2})
        assert game.status == GameStatus.PLAYING
        assert validate_config({"ghost_median": True, "golden_card": True}) is None
