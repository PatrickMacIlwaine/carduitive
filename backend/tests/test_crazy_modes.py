"""Tests for Flip-Flop (flip_every), Parity Patrol (parity_mode) and
Traps (traps_per_level), plus removal of the old Wild/joker mode."""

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


def _play_by_next_expected(game):
    """Play the public next_expected card until the level ends."""
    while game.status == GameStatus.PLAYING:
        expected = game.get_public_state()["next_expected"]
        assert expected is not None
        owner = next(
            pid for pid, h in game.player_hands.items() if expected in h.cards
        )
        result = game.handle_action(owner, "play", {"card": expected})
        assert "error" not in result, result


class TestFlipFlop:
    def test_flips_after_exactly_flip_every_plays(self):
        game = _make({"flip_every": 2})
        _set_hands(game, [10, 20, 30, 40], [15, 25, 35, 45])

        assert game.get_public_state()["current_direction"] == "ascending"
        assert game.get_public_state()["next_expected"] == 10

        game.handle_action("p1", "play", {"card": 10})
        assert game.get_public_state()["current_direction"] == "ascending"
        assert game.get_public_state()["next_expected"] == 15

        game.handle_action("p2", "play", {"card": 15})
        assert game.get_public_state()["current_direction"] == "descending"
        assert game.get_public_state()["next_expected"] == 45

        game.handle_action("p2", "play", {"card": 45})
        assert game.get_public_state()["current_direction"] == "descending"
        assert game.get_public_state()["next_expected"] == 40

        game.handle_action("p1", "play", {"card": 40})
        assert game.get_public_state()["current_direction"] == "ascending"
        assert game.get_public_state()["next_expected"] == 20

    def test_no_flip_when_disabled(self):
        game = _make({})
        _set_hands(game, [10, 20], [15, 25])
        game.handle_action("p1", "play", {"card": 10})
        assert game.get_public_state()["current_direction"] == "ascending"
        assert game.get_public_state()["next_expected"] == 15

    def test_flip_resets_on_advance(self):
        game = _make({"flip_every": 1})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS
        game.handle_action("p1", "advance", {})
        assert game.level == 2
        assert game.get_public_state()["current_direction"] == "ascending"
        assert game.flip_counter == 0

    def test_flip_starts_from_config_direction(self):
        game = _make({"direction": "descending", "flip_every": 1})
        assert game.get_public_state()["current_direction"] == "descending"
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    @pytest.mark.parametrize("bad", [0, -1, "4", 1.5, True])
    def test_invalid_flip_every_rejected(self, bad):
        with pytest.raises(ValueError):
            _make({"flip_every": bad})


class TestParity:
    def test_first_play_must_be_lowest_even(self):
        game = _make({"parity_mode": True})
        _set_hands(game, [1, 4], [3, 6])
        state = game.get_public_state()
        assert state["next_parity"] == "even"
        assert state["next_expected"] == 4

    def test_odd_extreme_first_fails(self):
        game = _make({"parity_mode": True})
        _set_hands(game, [1, 4], [3, 6])
        game.handle_action("p1", "play", {"card": 1})
        assert game.status == GameStatus.FAILED

    def test_odd_extreme_first_consumes_strike(self):
        game = _make({"parity_mode": True, "mistakes_allowed": 1})
        _set_hands(game, [1, 4], [3, 6])
        game.handle_action("p1", "play", {"card": 1})
        assert game.status == GameStatus.PLAYING
        assert game.get_public_state()["mistakes_remaining"] == 0
        assert game.get_public_state()["next_parity"] == "even"
        assert 1 in game.player_hands["p1"].cards

    def test_parity_alternates_even_odd_even(self):
        game = _make({"parity_mode": True})
        _set_hands(game, [2, 5, 8], [3, 6, 9])
        assert game.get_public_state()["next_expected"] == 2
        game.handle_action("p1", "play", {"card": 2})
        assert game.get_public_state()["next_parity"] == "odd"
        assert game.get_public_state()["next_expected"] == 3

        game.handle_action("p2", "play", {"card": 3})
        assert game.get_public_state()["next_parity"] == "even"
        assert game.get_public_state()["next_expected"] == 6

        game.handle_action("p2", "play", {"card": 6})
        assert game.get_public_state()["next_parity"] == "odd"
        assert game.get_public_state()["next_expected"] == 5

    def test_parity_uses_current_direction_extreme(self):
        game = _make({"parity_mode": True, "direction": "descending"})
        _set_hands(game, [2, 5, 8], [3, 6, 9])
        # Descending: highest even card first.
        assert game.get_public_state()["next_expected"] == 8

    def test_fallback_when_no_card_of_required_parity(self):
        game = _make({"parity_mode": True})
        _set_hands(game, [2, 4], [6, 8])
        game.handle_action("p1", "play", {"card": 2})
        assert game.get_public_state()["next_parity"] == "odd"
        # No odd cards remain: fall back to the extreme among all cards.
        assert game.get_public_state()["next_expected"] == 4
        game.handle_action("p1", "play", {"card": 4})
        assert game.status == GameStatus.PLAYING
        assert game.get_public_state()["next_parity"] == "even"
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_next_parity_exposed_only_when_parity_mode_on(self):
        assert "next_parity" not in _make({}).get_public_state()
        assert _make({"parity_mode": True}).get_public_state()["next_parity"] == "even"

    def test_parity_resets_on_advance(self):
        game = _make({"parity_mode": True})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS
        game.handle_action("p1", "advance", {})
        assert game.get_public_state()["next_parity"] == "even"

    @pytest.mark.parametrize("bad", ["yes", 1, 0, None])
    def test_invalid_parity_mode_rejected(self, bad):
        with pytest.raises(ValueError):
            _make({"parity_mode": bad})


class TestTraps:
    def test_exactly_traps_per_level_distinct_dealt_cards_trapped(self):
        game = _make({"traps_per_level": 2, "starting_level": 3})
        dealt = [c for h in game.player_hands.values() for c in h.cards]
        assert len(game.traps) == 2
        assert set(game.traps).issubset(set(dealt))

    def test_trap_identities_not_leaked(self):
        game = _make({"traps_per_level": 2, "starting_level": 3})
        assert len(game.traps) == 2
        public = game.get_public_state()
        assert "traps" not in public
        assert public["traps_triggered"] == 0
        for entry in public["player_hands"].values():
            assert "cards" not in entry
        for player_id in ("p1", "p2"):
            player_state = game.get_player_state(player_id)
            assert "traps" not in player_state
            # A player's private hand only ever shows their own cards.
            assert set(player_state["my_hand"]["cards"]) <= {
                c for c, pid in _all_cards(game) if pid == player_id
            }

    def test_playing_trap_flips_direction(self):
        game = _make({"traps_per_level": 1})
        _set_hands(game, [10, 20], [15, 25])
        game.traps = {10}
        assert game.get_public_state()["next_expected"] == 10
        game.handle_action("p1", "play", {"card": 10})
        assert game.get_public_state()["current_direction"] == "descending"
        assert game.get_public_state()["traps_triggered"] == 1
        assert game.get_public_state()["next_expected"] == 25
        assert any(a.type == "trap" and a.data["card"] == 10 for a in game.actions)

    def test_trap_played_out_of_order_does_not_trigger(self):
        game = _make({"traps_per_level": 1, "mistakes_allowed": 1})
        _set_hands(game, [10, 20], [15, 25])
        game.traps = {25}  # highest card: not the ascending extreme
        game.handle_action("p2", "play", {"card": 25})
        assert game.status == GameStatus.PLAYING
        assert game.get_public_state()["traps_triggered"] == 0
        assert game.get_public_state()["current_direction"] == "ascending"

    def test_traps_reset_on_advance(self):
        game = _make({"traps_per_level": 1})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS
        game.handle_action("p1", "advance", {})
        assert game.get_public_state()["traps_triggered"] == 0
        assert len(game.traps) == 1

    @pytest.mark.parametrize("bad", [-1, "2", 1.5, True])
    def test_invalid_traps_per_level_rejected(self, bad):
        with pytest.raises(ValueError):
            _make({"traps_per_level": bad})

    def test_traps_per_level_above_total_dealt_rejected(self):
        # Default level 1 with 2 players deals 2 cards in total.
        with pytest.raises(ValueError):
            _make({"traps_per_level": 3})


class TestCrazyModesCombined:
    def test_all_three_modes_complete_a_level(self):
        game = _make({
            "flip_every": 2,
            "parity_mode": True,
            "traps_per_level": 2,
            "starting_level": 4,
        })
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_trap_and_flip_every_can_both_fire(self):
        game = _make({"flip_every": 2, "traps_per_level": 1})
        _set_hands(game, [10, 20, 30, 40], [15, 25, 35, 45])
        game.traps = {15}  # second successful play is a trap
        game.handle_action("p1", "play", {"card": 10})
        assert game.get_public_state()["current_direction"] == "ascending"
        game.handle_action("p2", "play", {"card": 15})
        # Trap flips once and the flip_every counter reaches 2, so it flips
        # again: direction returns to ascending and the counter resets.
        assert game.get_public_state()["traps_triggered"] == 1
        assert game.get_public_state()["current_direction"] == "ascending"
        assert game.flip_counter == 0

    def test_wrong_play_does_not_advance_crazy_state(self):
        game = _make({
            "flip_every": 2,
            "parity_mode": True,
            "traps_per_level": 1,
            "mistakes_allowed": 1,
        })
        _set_hands(game, [2, 5, 8], [3, 6, 9])
        game.traps = {9}
        # Wrong play (highest, not the required lowest even card).
        game.handle_action("p2", "play", {"card": 9})
        assert game.status == GameStatus.PLAYING
        assert game.get_public_state()["next_parity"] == "even"
        assert game.get_public_state()["current_direction"] == "ascending"
        assert game.get_public_state()["traps_triggered"] == 0
        assert game.flip_counter == 0

    def test_flags_off_preserves_existing_behavior(self):
        game = _make({})
        state = game.get_public_state()
        assert state["current_direction"] == "ascending"
        assert state["traps_triggered"] == 0
        assert "next_parity" not in state
        # Playing the plain extreme still completes the level.
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS


class TestJokerRemoval:
    def test_hands_contain_no_zero_cards(self):
        game = _make({})
        all_values = [c for h in game.player_hands.values() for c in h.cards]
        assert all(1 <= c <= 100 for c in all_values)
        assert 0 not in all_values

    def test_playing_card_zero_is_an_error(self):
        game = _make({})
        result = game.handle_action("p1", "play", {"card": 0})
        assert "error" in result
        assert game.status == GameStatus.PLAYING

    def test_jokers_per_level_is_ignored(self):
        # Unknown config keys are ignored like any other; no wild cards appear.
        game = _make({"jokers_per_level": 1})
        all_values = [c for h in game.player_hands.values() for c in h.cards]
        assert 0 not in all_values
