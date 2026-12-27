"""Tests for Snake (snake) mode.

Snake only kicks in after the first successful play: the required
card is then the smallest remaining card strictly greater than the
last played card, wrapping to the smallest remaining card when no
greater card remains. Chaos still beats snake; snake beats
chain/median/zigzag/parity/filter for plays after the first.
"""

import random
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
PLAYERS_3 = [
    MockPlayer("p1", "Alice"),
    MockPlayer("p2", "Bob"),
    MockPlayer("p3", "Carol"),
]


def _make(config, players=PLAYERS):
    game = ClassicCarduitive("TEST", players)
    game.start_game(config)
    return game


def _remaining_cards(game):
    return [card for h in game.player_hands.values() for card in h.cards]


def _set_hands(game, p1_cards, p2_cards, p3_cards=None):
    """Replace dealt hands with a deterministic setup for precise tests."""
    game.player_hands["p1"].cards = list(p1_cards)
    game.player_hands["p2"].cards = list(p2_cards)
    if p3_cards is not None:
        game.player_hands["p3"].cards = list(p3_cards)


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
        result = game.handle_action(
            _owner_for(game, expected), "play", {"card": expected}
        )
        assert "error" not in result, result
    raise AssertionError("Level did not finish within 200 plays")


class TestSnake:
    def test_defaults_off(self):
        game = _make({})
        assert game.config["snake"] is False
        assert game.get_public_state()["next_expected"] == min(_remaining_cards(game))

    def test_snake_exposed_in_public_config(self):
        assert _make({"snake": True}).get_public_state()["config"]["snake"] is True

    def test_first_play_is_min_remaining(self):
        random.seed(7)
        game = _make({"snake": True})
        assert game.played_cards == []
        assert game.get_public_state()["next_expected"] == min(_remaining_cards(game))

    def test_first_play_uses_normal_rule_when_other_modes_set(self):
        # Median first: sorted [5, 12, 22, 25, 30, 35, 40, 45], index
        # (8 - 1) // 2 == 3 -> 25. Snake must not force the minimum.
        game = _make({"snake": True, "median_mode": True})
        _set_hands(game, [5, 22, 30, 40], [12, 25, 35, 45])
        assert game.get_public_state()["next_expected"] == 25

    def test_second_play_is_smallest_greater_than_last_fixed_hands(self):
        game = _make({"snake": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 10
        game.handle_action("p1", "play", {"card": 10})
        # Smallest remaining card strictly greater than 10 is 15.
        assert game.get_public_state()["next_expected"] == 15
        game.handle_action("p2", "play", {"card": 15})
        assert game.get_public_state()["next_expected"] == 20
        game.handle_action("p1", "play", {"card": 20})
        assert game.get_public_state()["next_expected"] == 25

    def test_second_play_is_smallest_greater_from_real_dealt_hand(self):
        # Hand-compute the snake expectation from the actual remaining
        # cards instead of trusting next_expected.
        random.seed(42)
        game = _make({"snake": True, "starting_level": 3})
        assert len(_remaining_cards(game)) == 6
        first = game.get_public_state()["next_expected"]
        assert first == min(_remaining_cards(game))
        game.handle_action(_owner_for(game, first), "play", {"card": first})
        remaining = _remaining_cards(game)
        greater = [c for c in remaining if c > first]
        expected = min(greater) if greater else min(remaining)
        assert game.get_public_state()["next_expected"] == expected

    def test_snake_ignores_direction_after_first_play(self):
        # First play uses the normal (descending) extreme: 35. After
        # that, snake is ascending: no remaining card is greater than
        # 35, so it wraps to the smallest remaining card, 10 -- not
        # the descending extreme, 30.
        game = _make({"snake": True, "direction": "descending"})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 35
        game.handle_action("p2", "play", {"card": 35})
        assert game.get_public_state()["next_expected"] == 10
        game.handle_action("p1", "play", {"card": 10})
        assert game.get_public_state()["next_expected"] == 15

    def test_wrap_around_when_last_played_is_largest(self):
        # Zigzag makes the first play the largest card (35). Snake
        # then has no greater remaining card, so it wraps to the
        # smallest remaining card (10) and climbs from there.
        game = _make({"snake": True, "zigzag": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 35
        game.handle_action("p2", "play", {"card": 35})
        assert game.get_public_state()["next_expected"] == 10
        game.handle_action("p1", "play", {"card": 10})
        assert game.get_public_state()["next_expected"] == 15
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS
        assert game.played_cards == [35, 10, 15, 20, 25, 30]

    def test_snake_takes_precedence_over_median_after_first_play(self):
        # Median first is 30 (index (5 - 1) // 2 of [10, 20, 30, 40,
        # 50]). Median next would be 20, but snake requires the
        # smallest remaining card greater than 30: 40.
        game = _make({"snake": True, "median_mode": True})
        _set_hands(game, [10, 20, 30], [40, 50])
        assert game.get_public_state()["next_expected"] == 30
        game.handle_action("p1", "play", {"card": 30})
        assert game.get_public_state()["next_expected"] == 40

    def test_snake_takes_precedence_over_parity_and_filter_after_first(self):
        # Parity first: lowest even card is 4. Parity/filter ("odd")
        # next would be 1, but snake requires the smallest remaining
        # card greater than 4: 6.
        game = _make({
            "snake": True, "parity_mode": True, "filter_mode": "odd",
        })
        _set_hands(game, [1, 4], [3, 6])
        assert game.get_public_state()["next_expected"] == 4
        game.handle_action("p1", "play", {"card": 4})
        assert game.get_public_state()["next_expected"] == 6

    def test_snake_takes_precedence_over_zigzag_after_first_play(self):
        # Zigzag first is 35, second is 10 (both rules agree so far);
        # zigzag third would be the highest remaining, 30, but snake
        # requires the smallest remaining card greater than 10: 15.
        game = _make({"snake": True, "zigzag": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        game.handle_action("p2", "play", {"card": 35})
        game.handle_action("p1", "play", {"card": 10})
        assert game.get_public_state()["next_expected"] == 15

    def test_chaos_beats_snake_after_first_play(self):
        game = _make({"snake": True, "chaos": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        # Force a deterministic first chaos target, then play it.
        game.chaos_target = 10
        game.handle_action("p1", "play", {"card": 10})
        # Snake would require 15; pin the chaos target to a remaining
        # card that is not the snake successor.
        game.chaos_target = 35
        assert game.get_public_state()["next_expected"] == 35

    def test_wrong_play_fails(self):
        game = _make({"snake": True})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        # Snake requires 15 after 10; playing 20 (a valid card in
        # hand, but not the required one) fails the level.
        game.handle_action("p1", "play", {"card": 10})
        game.handle_action("p1", "play", {"card": 20})
        assert game.status == GameStatus.FAILED

    def test_wrong_play_after_first_consumes_strike_without_failing(self):
        game = _make({"snake": True, "mistakes_allowed": 1})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        game.handle_action("p1", "play", {"card": 10})
        game.handle_action("p1", "play", {"card": 20})
        assert game.status == GameStatus.PLAYING
        assert game.get_public_state()["mistakes_remaining"] == 0
        assert game.get_public_state()["next_expected"] == 15
        assert 20 in game.player_hands["p1"].cards
        assert game.played_cards == [10]

    def test_snake_resets_on_advance(self):
        game = _make({"snake": True})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS
        game.handle_action("p1", "advance", {})
        assert game.level == 2
        assert game.status == GameStatus.PLAYING
        assert game.played_cards == []
        # First play of level 2 is the normal extreme again.
        assert game.get_public_state()["next_expected"] == min(_remaining_cards(game))
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_snake_completes_level_via_next_expected(self):
        game = _make({"snake": True, "starting_level": 4})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("players", [PLAYERS, PLAYERS_3], ids=["2-player", "3-player"])
def test_snake_completes_seeded_levels_in_ascending_order(seed, players):
    random.seed(seed)
    game = _make({"snake": True, "starting_level": 2}, players=players)
    initial = sorted(_remaining_cards(game))
    _play_by_next_expected(game)
    assert game.status == GameStatus.SUCCESS
    # Plain snake plays the dealt cards in ascending order: each play
    # is the smallest remaining card greater than the previous one.
    assert game.played_cards == initial


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_snake_wraps_around_and_completes_seeded_levels(seed):
    # Zigzag forces the largest card first, so the next_expected loop
    # must wrap to the smallest remaining card before climbing back
    # up; the level still completes.
    random.seed(seed)
    game = _make({"snake": True, "zigzag": True, "starting_level": 2})
    initial = sorted(_remaining_cards(game))
    _play_by_next_expected(game)
    assert game.status == GameStatus.SUCCESS
    assert game.played_cards == [initial[-1]] + initial[:-1]


class TestSnakeValidation:
    @pytest.mark.parametrize("bad", ["yes", 1, 0, None, 1.0])
    def test_invalid_snake_rejected_by_start_game(self, bad):
        with pytest.raises(ValueError, match="snake"):
            _make({"snake": bad})

    @pytest.mark.parametrize("value", [True, False])
    def test_valid_snake_accepted_by_start_game(self, value):
        assert _make({"snake": value}).config["snake"] is value

    def test_snake_with_chain_gap_rejected_by_start_game(self):
        with pytest.raises(ValueError, match="snake"):
            _make({"snake": True, "chain_gap": 5})

    def test_snake_false_with_chain_gap_accepted_by_start_game(self):
        assert _make({"snake": False, "chain_gap": 5}).config["chain_gap"] == 5

    def test_snake_with_chain_gap_none_accepted_by_start_game(self):
        assert _make({"snake": True, "chain_gap": None}).config["snake"] is True

    @pytest.mark.parametrize("value", [True, False])
    def test_valid_snake_accepted_by_validate_config(self, value):
        assert validate_config({"snake": value}) is None

    @pytest.mark.parametrize("value", [1, 0, "yes", None, 1.0])
    def test_invalid_snake_rejected_by_validate_config(self, value):
        with pytest.raises(ValueError, match="snake"):
            validate_config({"snake": value})

    def test_snake_with_chain_gap_rejected_by_validate_config(self):
        with pytest.raises(ValueError, match="snake"):
            validate_config({"snake": True, "chain_gap": 5})

    def test_snake_false_with_chain_gap_accepted_by_validate_config(self):
        assert validate_config({"snake": False, "chain_gap": 5}) is None

    def test_snake_with_chain_gap_none_accepted_by_validate_config(self):
        assert validate_config({"snake": True, "chain_gap": None}) is None
