"""Tests for filter_mode, chaos and random_direction variants."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from dataclasses import dataclass
from app.games.classic import ClassicCarduitive
from app.games.base import GameStatus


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
    return sorted((card, h.player_id) for h in game.player_hands.values() for card in h.cards)


def _set_hands(game, p1_cards, p2_cards):
    """Replace dealt hands with a deterministic setup for precise tests."""
    game.player_hands["p1"].cards = list(p1_cards)
    game.player_hands["p2"].cards = list(p2_cards)


def _remaining_cards(game):
    return [card for h in game.player_hands.values() for card in h.cards]


def _play_by_next_expected(game):
    """Play the public next_expected card until the level ends."""
    for _ in range(200):
        if game.status != GameStatus.PLAYING:
            return
        expected = game.get_public_state()["next_expected"]
        assert expected is not None
        assert expected in _remaining_cards(game)
        owner = next(
            pid for pid, h in game.player_hands.items() if expected in h.cards
        )
        result = game.handle_action(owner, "play", {"card": expected})
        assert "error" not in result, result
    raise AssertionError("Level did not finish within 200 plays")


class TestFilterSets:
    def test_primes_up_to_20(self):
        assert ClassicCarduitive._primes_up_to(20) == {2, 3, 5, 7, 11, 13, 17, 19}

    def test_fibonacci_up_to_20(self):
        assert ClassicCarduitive._fibonacci_up_to(20) == {1, 2, 3, 5, 8, 13}


class TestFilterMode:
    def test_odd_required_is_lowest_odd_ascending(self):
        game = _make({"filter_mode": "odd"})
        _set_hands(game, [2, 3, 6], [4, 5])
        assert game.get_public_state()["next_expected"] == 3

    def test_odd_lowest_even_fails(self):
        game = _make({"filter_mode": "odd"})
        _set_hands(game, [2, 3, 6], [4, 5])
        game.handle_action("p1", "play", {"card": 2})
        assert game.status == GameStatus.FAILED

    def test_odd_lowest_even_consumes_strike(self):
        game = _make({"filter_mode": "odd", "mistakes_allowed": 1})
        _set_hands(game, [2, 3, 6], [4, 5])
        game.handle_action("p1", "play", {"card": 2})
        assert game.status == GameStatus.PLAYING
        assert game.get_public_state()["mistakes_remaining"] == 0
        assert game.get_public_state()["next_expected"] == 3
        assert 2 in game.player_hands["p1"].cards

    def test_odd_fallback_after_odds_exhausted(self):
        game = _make({"filter_mode": "odd"})
        _set_hands(game, [1, 4], [2, 6])
        assert game.get_public_state()["next_expected"] == 1
        game.handle_action("p1", "play", {"card": 1})
        # No odd cards remain: fall back to lowest remaining (even).
        assert game.get_public_state()["next_expected"] == 2
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_odd_descending_uses_highest_odd(self):
        game = _make({"filter_mode": "odd", "direction": "descending"})
        _set_hands(game, [1, 3], [4, 6])
        assert game.get_public_state()["next_expected"] == 3

    def test_even_required_is_lowest_even(self):
        game = _make({"filter_mode": "even"})
        _set_hands(game, [1, 2, 3], [4, 5])
        assert game.get_public_state()["next_expected"] == 2

    def test_prime_required_is_lowest_prime(self):
        game = _make({"filter_mode": "prime"})
        _set_hands(game, [4, 7, 9], [10, 11])
        assert game.get_public_state()["next_expected"] == 7

    def test_prime_descending_uses_highest_prime(self):
        game = _make({"filter_mode": "prime", "direction": "descending"})
        _set_hands(game, [4, 7, 9], [10, 11])
        assert game.get_public_state()["next_expected"] == 11

    def test_prime_fallback_when_no_primes_remain(self):
        game = _make({"filter_mode": "prime"})
        _set_hands(game, [4, 6], [9, 10])
        assert game.get_public_state()["next_expected"] == 4

    def test_fibonacci_required_is_lowest_fibonacci(self):
        game = _make({"filter_mode": "fibonacci"})
        _set_hands(game, [4, 9], [6, 8])
        assert game.get_public_state()["next_expected"] == 8

    def test_fibonacci_descending_uses_highest_fibonacci(self):
        game = _make({"filter_mode": "fibonacci", "direction": "descending"})
        _set_hands(game, [4, 9], [6, 13])
        assert game.get_public_state()["next_expected"] == 13

    def test_fibonacci_fallback_when_no_fibonacci_remain(self):
        game = _make({"filter_mode": "fibonacci"})
        _set_hands(game, [4, 6], [9, 10])
        assert game.get_public_state()["next_expected"] == 4

    def test_filter_completes_level_via_next_expected(self):
        game = _make({"filter_mode": "prime", "starting_level": 4})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_parity_takes_precedence_over_filter(self):
        # parity_mode requires an even card first; filter_mode "odd" alone
        # would require 1, but parity wins.
        game = _make({"parity_mode": True, "filter_mode": "odd"})
        _set_hands(game, [1, 4], [3, 6])
        assert game.get_public_state()["next_expected"] == 4

    @pytest.mark.parametrize("bad", ["bogus", "Odd", "", None, 1, True])
    def test_invalid_filter_mode_rejected(self, bad):
        with pytest.raises(ValueError):
            _make({"filter_mode": bad})


class TestChaos:
    def test_next_expected_is_always_a_remaining_card(self):
        game = _make({"chaos": True})
        expected = game.get_public_state()["next_expected"]
        assert expected in _remaining_cards(game)
        assert expected == game.chaos_target

    def test_next_expected_valid_after_hands_replaced(self):
        game = _make({"chaos": True})
        _set_hands(game, [10, 20], [15, 25])
        expected = game.get_public_state()["next_expected"]
        assert expected in {10, 20, 15, 25}
        assert expected == game.chaos_target

    def test_playing_next_expected_completes_level(self):
        game = _make({"chaos": True, "starting_level": 4})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_playing_different_remaining_card_fails(self):
        game = _make({"chaos": True})
        expected = game.get_public_state()["next_expected"]
        other, owner = next(
            (card, pid) for card, pid in _all_cards(game) if card != expected
        )
        game.handle_action(owner, "play", {"card": other})
        assert game.status == GameStatus.FAILED

    def test_wrong_play_consumes_strike_and_keeps_target(self):
        game = _make({"chaos": True, "mistakes_allowed": 1})
        expected = game.get_public_state()["next_expected"]
        other, owner = next(
            (card, pid) for card, pid in _all_cards(game) if card != expected
        )
        game.handle_action(owner, "play", {"card": other})
        assert game.status == GameStatus.PLAYING
        assert game.get_public_state()["mistakes_remaining"] == 0
        assert game.chaos_target == expected
        assert game.get_public_state()["next_expected"] == expected

    def test_chaos_target_changes_after_successful_play(self):
        game = _make({"chaos": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        previous = game.get_public_state()["next_expected"]
        assert previous == game.chaos_target
        owner = next(pid for pid, h in game.player_hands.items() if previous in h.cards)
        game.handle_action(owner, "play", {"card": previous})
        assert game.chaos_target != previous
        assert game.chaos_target in _remaining_cards(game)
        assert game.get_public_state()["next_expected"] == game.chaos_target

    def test_chaos_resets_on_advance(self):
        game = _make({"chaos": True})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS
        assert game.chaos_target is None
        game.handle_action("p1", "advance", {})
        assert game.level == 2
        assert game.status == GameStatus.PLAYING
        assert game.chaos_target in _remaining_cards(game)
        assert game.get_public_state()["next_expected"] == game.chaos_target
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    @pytest.mark.parametrize("bad", ["yes", 1, 0, None])
    def test_invalid_chaos_rejected(self, bad):
        with pytest.raises(ValueError):
            _make({"chaos": bad})


class TestRandomDirection:
    def test_level_completes_playing_next_expected(self):
        game = _make({"random_direction": True, "starting_level": 4})
        seen = set()
        for _ in range(200):
            if game.status != GameStatus.PLAYING:
                break
            state = game.get_public_state()
            assert state["current_direction"] in ("ascending", "descending")
            seen.add(state["current_direction"])
            expected = state["next_expected"]
            assert expected is not None
            owner = next(pid for pid, h in game.player_hands.items() if expected in h.cards)
            result = game.handle_action(owner, "play", {"card": expected})
            assert "error" not in result, result
        else:
            raise AssertionError("Level did not finish")
        assert game.status == GameStatus.SUCCESS
        # Directions were valid throughout (see asserts above); no
        # requirement that both occurred on any particular run.

    def test_random_direction_resets_cleanly_on_advance(self):
        game = _make({"random_direction": True})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS
        game.handle_action("p1", "advance", {})
        assert game.level == 2
        assert game.status == GameStatus.PLAYING
        assert game.config["random_direction"] is True
        assert game.get_public_state()["current_direction"] in ("ascending", "descending")
        # A fresh level resets to the configured starting direction.
        assert game.current_direction == "ascending"
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_direction_unchanged_when_random_direction_off(self):
        game = _make({})
        _set_hands(game, [10, 20], [15, 25])
        game.handle_action("p1", "play", {"card": 10})
        assert game.get_public_state()["current_direction"] == "ascending"

    @pytest.mark.parametrize("bad", ["yes", 1, 0, None])
    def test_invalid_random_direction_rejected(self, bad):
        with pytest.raises(ValueError):
            _make({"random_direction": bad})


class TestCombinedAndRegression:
    def test_chaos_with_flip_and_traps_completes_level(self):
        game = _make({
            "chaos": True,
            "flip_every": 2,
            "traps_per_level": 2,
            "starting_level": 4,
        })
        # _play_by_next_expected asserts next_expected is a remaining card
        # each step; chaos overrides direction flips from traps/flip_every.
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_new_flags_off_preserves_plain_extreme(self):
        game = _make({})
        assert game.config["filter_mode"] == "all"
        assert game.config["chaos"] is False
        assert game.config["random_direction"] is False
        assert game.get_public_state()["next_expected"] == min(
            c for c, _ in _all_cards(game)
        )
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_new_flags_exposed_in_public_config(self):
        game = _make({
            "filter_mode": "prime",
            "chaos": True,
            "random_direction": True,
        })
        config = game.get_public_state()["config"]
        assert config["filter_mode"] == "prime"
        assert config["chaos"] is True
        assert config["random_direction"] is True
