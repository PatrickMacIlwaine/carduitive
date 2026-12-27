"""Tests for graceful deck exhaustion (deck conquered).

With the default config (starting_level 1, 1 extra card per player
per level, deck_size 100), the highest playable level is 50 for 2
players (50 cards each) and 25 for 4 players (25 cards each).
Advancing past those levels must end the run with a SUCCESS /
deck_conquered progression instead of raising ValueError, while a
fresh start_game at an impossible level still raises.
"""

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


PLAYERS_2 = [MockPlayer("p1", "Alice"), MockPlayer("p2", "Bob")]
PLAYERS_4 = [
    MockPlayer("p1", "Alice"),
    MockPlayer("p2", "Bob"),
    MockPlayer("p3", "Carol"),
    MockPlayer("p4", "Dave"),
]


def _owner_for(game, card):
    return next(pid for pid, hand in game.player_hands.items() if card in hand.cards)


def _complete_level(game):
    """Play the public next_expected card until the level ends."""
    for _ in range(200):
        if game.status != GameStatus.PLAYING:
            return
        expected = game.get_public_state()["next_expected"]
        assert expected is not None
        result = game.handle_action(_owner_for(game, expected), "play", {"card": expected})
        assert "error" not in result, result
    raise AssertionError("Level did not finish within 200 plays")


def _make_at_level(level, players, config=None):
    game = ClassicCarduitive("TEST", players)
    game.level = level
    game.start_game(config or {})
    return game


class TestDeckConquered:
    def test_two_players_level_50_conquers_deck_and_restarts_at_level_1(self):
        game = _make_at_level(50, PLAYERS_2)
        assert game.status == GameStatus.PLAYING
        assert game._deck_conquered is False
        # 50 cards per player, 100 in total — exactly fills the deck.
        assert sum(hand.card_count for hand in game.player_hands.values()) == 100

        _complete_level(game)
        assert game.status == GameStatus.SUCCESS

        result = game.handle_action("p1", "advance", {})
        assert "error" not in result, result
        assert game.status == GameStatus.SUCCESS
        assert game._deck_conquered is True
        assert game.level == 50
        assert any(a.type == "deck_conquered" for a in game.actions)

        progression = result["progression"]
        assert progression["available_actions"] == ["restart"]
        assert "Deck conquered" in progression["message"]
        assert progression["next_level"] is None
        assert progression["play_history"] == []
        # Same keys as the normal success progression.
        assert set(progression) == {"available_actions", "message", "next_level", "play_history"}

        # Restart from a conquered deck goes to level 1 (even though the
        # default failure_mode is forgiving) and clears the flag.
        restart_result = game.handle_action("p1", "restart", {})
        assert "error" not in restart_result, restart_result
        assert game.level == 1
        assert game.status == GameStatus.PLAYING
        assert game._deck_conquered is False

    def test_four_players_level_25_conquers_deck(self):
        game = _make_at_level(25, PLAYERS_4)
        assert game.status == GameStatus.PLAYING
        assert sum(hand.card_count for hand in game.player_hands.values()) == 100

        _complete_level(game)
        assert game.status == GameStatus.SUCCESS

        result = game.handle_action("p1", "advance", {})
        assert "error" not in result, result
        assert game.status == GameStatus.SUCCESS
        assert game._deck_conquered is True
        assert game.level == 25

        progression = result["progression"]
        assert progression["available_actions"] == ["restart"]
        assert "Deck conquered" in progression["message"]
        assert progression["next_level"] is None
        assert progression["play_history"] == []

        restart_result = game.handle_action("p1", "restart", {})
        assert "error" not in restart_result, restart_result
        assert game.level == 1
        assert game.status == GameStatus.PLAYING
        assert game._deck_conquered is False

    def test_normal_advance_still_works(self):
        game = _make_at_level(1, PLAYERS_2)
        _complete_level(game)
        assert game.status == GameStatus.SUCCESS

        assert "advance" in game.get_public_state()["progression"]["available_actions"]
        assert game.get_public_state()["progression"]["next_level"] == 2

        result = game.handle_action("p1", "advance", {})
        assert "error" not in result, result
        assert game.level == 2
        assert game.status == GameStatus.PLAYING
        assert game._deck_conquered is False

    def test_fresh_start_beyond_deck_still_raises(self):
        game = ClassicCarduitive("TEST", PLAYERS_2)
        game.level = 51
        with pytest.raises(ValueError, match="Not enough cards in deck"):
            game.start_game({})

    def test_restart_on_plain_success_still_errors(self):
        game = _make_at_level(1, PLAYERS_2)
        _complete_level(game)
        assert game.status == GameStatus.SUCCESS
        assert game._deck_conquered is False

        result = game.handle_action("p1", "restart", {})
        assert "error" in result
        assert game.level == 1
        assert game.status == GameStatus.SUCCESS
