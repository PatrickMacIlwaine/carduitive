"""Tests for Zigzag (zigzag) and Median (median_mode) variants."""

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


def _all_cards(game):
    return sorted(
        (card, h.player_id) for h in game.player_hands.values() for card in h.cards
    )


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


class TestZigzag:
    def test_first_play_is_highest(self):
        game = _make({"zigzag": True})
        assert game.get_public_state()["next_expected"] == max(_remaining_cards(game))
        assert game.get_public_state()["zigzag_next"] == "highest"

    def test_alternates_highest_lowest_highest(self):
        game = _make({"zigzag": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])

        # First: highest remaining.
        assert game.get_public_state()["next_expected"] == 35
        assert game.get_public_state()["zigzag_next"] == "highest"
        game.handle_action("p2", "play", {"card": 35})

        # Second: lowest of the remaining [10, 15, 20, 25, 30].
        assert game.get_public_state()["zigzag_next"] == "lowest"
        assert game.get_public_state()["next_expected"] == 10
        game.handle_action("p1", "play", {"card": 10})

        # Third: highest of the remaining [15, 20, 25, 30].
        assert game.get_public_state()["zigzag_next"] == "highest"
        assert game.get_public_state()["next_expected"] == 30

    def test_completes_level_via_next_expected(self):
        game = _make({"zigzag": True, "starting_level": 4})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_wrong_play_fails(self):
        game = _make({"zigzag": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 35
        game.handle_action("p1", "play", {"card": 10})
        assert game.status == GameStatus.FAILED

    def test_wrong_play_consumes_strike_without_toggling(self):
        game = _make({"zigzag": True, "mistakes_allowed": 1})
        _set_hands(game, [10, 20, 30], [15, 25, 35])

        game.handle_action("p1", "play", {"card": 10})
        assert game.status == GameStatus.PLAYING
        assert game.get_public_state()["mistakes_remaining"] == 0
        assert game.get_public_state()["zigzag_next"] == "highest"
        assert game.zigzag_high_next is True
        assert game.get_public_state()["next_expected"] == 35
        assert 10 in game.player_hands["p1"].cards

        # A successful play does toggle.
        game.handle_action("p2", "play", {"card": 35})
        assert game.get_public_state()["zigzag_next"] == "lowest"
        assert game.zigzag_high_next is False

    def test_zigzag_next_resets_to_highest_on_advance(self):
        game = _make({"zigzag": True})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS
        game.handle_action("p1", "advance", {})
        assert game.level == 2
        assert game.status == GameStatus.PLAYING
        assert game.zigzag_high_next is True
        assert game.get_public_state()["zigzag_next"] == "highest"
        assert game.get_public_state()["next_expected"] == max(_remaining_cards(game))
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_zigzag_next_resets_on_restart(self):
        game = _make({"zigzag": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        game.handle_action("p1", "play", {"card": 10})
        assert game.status == GameStatus.FAILED
        game.handle_action("p1", "restart", {})
        assert game.status == GameStatus.PLAYING
        assert game.zigzag_high_next is True
        assert game.get_public_state()["zigzag_next"] == "highest"

    def test_zigzag_next_present_only_when_zigzag_on(self):
        assert "zigzag_next" not in _make({}).get_public_state()
        assert "zigzag_next" not in _make({"median_mode": True}).get_public_state()
        assert _make({"zigzag": True}).get_public_state()["zigzag_next"] == "highest"

    def test_zigzag_defaults_off(self):
        game = _make({})
        assert game.config["zigzag"] is False
        assert game.config["median_mode"] is False
        assert game.zigzag_high_next is True
        assert game.get_public_state()["next_expected"] == min(_remaining_cards(game))

    def test_zigzag_takes_precedence_over_parity_and_filter(self):
        # Parity (lowest even) and filter "odd" would both pick a
        # non-extreme; zigzag wins with the highest card.
        game = _make({"zigzag": True, "parity_mode": True, "filter_mode": "odd"})
        _set_hands(game, [1, 4], [3, 6])
        assert game.get_public_state()["next_expected"] == 6


class TestMedian:
    def test_next_expected_is_lower_median_at_start_and_after_each_play(self):
        game = _make({"median_mode": True, "starting_level": 4})
        while game.status == GameStatus.PLAYING:
            remaining = _remaining_cards(game)
            sorted_remaining = sorted(remaining)
            expected = sorted_remaining[(len(sorted_remaining) - 1) // 2]
            assert game.get_public_state()["next_expected"] == expected
            result = game.handle_action(
                _owner_for(game, expected), "play", {"card": expected}
            )
            assert "error" not in result, result
        assert game.status == GameStatus.SUCCESS

    def test_even_count_uses_lower_of_two_middle_cards(self):
        # Hand-computed: sorted remaining is [10, 15, 20, 25, 30, 35, 40, 45];
        # n=8, index (8-1)//2 == 3, so the lower median is 25 (not 30).
        game = _make({"median_mode": True})
        _set_hands(game, [10, 20, 30, 40], [15, 25, 35, 45])
        assert sorted(_remaining_cards(game)) == [10, 15, 20, 25, 30, 35, 40, 45]
        assert game.get_public_state()["next_expected"] == 25

        game.handle_action("p2", "play", {"card": 25})
        # Remaining sorted: [10, 15, 20, 30, 35, 40, 45]; n=7, index 3 -> 30.
        assert game.get_public_state()["next_expected"] == 30

    def test_even_count_from_real_dealt_hand(self):
        # starting_level=2 with 2 players deals exactly 4 cards (even).
        # Verify against the sorted list of the actually dealt hand.
        game = _make({"median_mode": True, "starting_level": 2})
        remaining = _remaining_cards(game)
        assert len(remaining) == 4
        sorted_remaining = sorted(remaining)
        assert game.get_public_state()["next_expected"] == sorted_remaining[(4 - 1) // 2]
        # Index 1 is the lower of the two middle cards.
        assert game.get_public_state()["next_expected"] == sorted_remaining[1]

    def test_completes_level_via_next_expected(self):
        game = _make({"median_mode": True, "starting_level": 4})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_median_ignores_direction(self):
        for direction in ("ascending", "descending"):
            game = _make({"median_mode": True, "direction": direction})
            _set_hands(game, [10, 20, 30, 40], [15, 25, 35, 45])
            assert game.get_public_state()["next_expected"] == 25
            game.handle_action("p2", "play", {"card": 25})
            assert game.get_public_state()["next_expected"] == 30

    def test_median_takes_precedence_over_parity_and_filter(self):
        # Parity (lowest even) would pick 4 and filter "odd" would pick 1;
        # median of sorted [1, 3, 4, 6] is index 1 -> 3.
        game = _make({"median_mode": True, "parity_mode": True, "filter_mode": "odd"})
        _set_hands(game, [1, 4], [3, 6])
        assert game.get_public_state()["next_expected"] == 3

    def test_wrong_play_fails(self):
        game = _make({"median_mode": True})
        _set_hands(game, [10, 20, 30, 40], [15, 25, 35, 45])
        game.handle_action("p1", "play", {"card": 10})
        assert game.status == GameStatus.FAILED

    def test_median_resets_cleanly_on_advance(self):
        game = _make({"median_mode": True})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS
        game.handle_action("p1", "advance", {})
        assert game.level == 2
        assert game.status == GameStatus.PLAYING
        remaining = _remaining_cards(game)
        assert game.get_public_state()["next_expected"] == sorted(remaining)[
            (len(remaining) - 1) // 2
        ]
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS


class TestValidation:
    @pytest.mark.parametrize("bad", ["yes", 1, 0, None])
    def test_invalid_zigzag_rejected_by_start_game(self, bad):
        with pytest.raises(ValueError, match="zigzag"):
            _make({"zigzag": bad})

    @pytest.mark.parametrize("bad", ["yes", 1, 0, None])
    def test_invalid_median_mode_rejected_by_start_game(self, bad):
        with pytest.raises(ValueError, match="median_mode"):
            _make({"median_mode": bad})

    def test_zigzag_and_median_together_rejected_by_start_game(self):
        with pytest.raises(ValueError):
            _make({"zigzag": True, "median_mode": True})

    def test_zigzag_and_median_together_rejected_by_validate_config(self):
        with pytest.raises(ValueError):
            validate_config({"zigzag": True, "median_mode": True})

    @pytest.mark.parametrize("key", ["zigzag", "median_mode"])
    @pytest.mark.parametrize("value", [True, False])
    def test_validate_config_accepts_valid_bools(self, key, value):
        assert validate_config({key: value}) is None

    @pytest.mark.parametrize("value", [1, 0, "yes", "no", None, 1.0])
    def test_validate_config_rejects_invalid_zigzag(self, value):
        with pytest.raises(ValueError, match="zigzag"):
            validate_config({"zigzag": value})

    @pytest.mark.parametrize("value", [1, 0, "yes", "no", None, 1.0])
    def test_validate_config_rejects_invalid_median_mode(self, value):
        with pytest.raises(ValueError, match="median_mode"):
            validate_config({"median_mode": value})

    def test_validate_config_accepts_zigzag_alone_and_median_alone(self):
        assert validate_config({"zigzag": True}) is None
        assert validate_config({"median_mode": True}) is None
        assert validate_config({"zigzag": False, "median_mode": False}) is None


class TestCombined:
    def test_zigzag_with_flip_every_completes_level(self):
        game = _make({
            "zigzag": True,
            "flip_every": 2,
            "starting_level": 4,
        })
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_flags_exposed_in_public_config(self):
        assert _make({"zigzag": True}).get_public_state()["config"]["zigzag"] is True
        assert (
            _make({"median_mode": True}).get_public_state()["config"]["median_mode"]
            is True
        )
