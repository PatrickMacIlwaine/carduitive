"""Tests for the Wild (joker) mode: jokers_per_level."""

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


def _real_cards(game):
    return sorted((c, h.player_id) for h in game.player_hands.values() for c in h.cards if c != 0)


class TestJokers:
    def test_joker_dealt(self):
        game = _make({"jokers_per_level": 1})
        jokers = [c for h in game.player_hands.values() for c in h.cards if c == 0]
        assert len(jokers) == 1

    def test_next_expected_ignores_jokers(self):
        game = _make({"jokers_per_level": 1})
        assert game.get_public_state()["next_expected"] == min(c for c, _ in _real_cards(game))
        assert game.get_public_state()["next_expected"] != 0

    def test_joker_playable_first_and_never_fails(self):
        game = _make({"jokers_per_level": 1})
        owner = next(pid for pid, h in game.player_hands.items() if 0 in h.cards)
        result = game.handle_action(owner, "play", {"card": 0})
        assert "error" not in result
        assert game.status == GameStatus.PLAYING
        assert game.played_cards == [0]

    def test_number_play_still_uses_extreme(self):
        game = _make({"jokers_per_level": 1})
        card, pid = _real_cards(game)[-1]  # highest — wrong ascending
        game.handle_action(pid, "play", {"card": card})
        assert game.status == GameStatus.FAILED

    def test_public_state_never_leaks_joker_ownership(self):
        game = _make({"jokers_per_level": 1})
        for entry in game.get_public_state()["player_hands"].values():
            assert "cards" not in entry

    def test_too_many_jokers_rejected(self):
        with pytest.raises(ValueError):
            _make({"jokers_per_level": 3})  # only 2 players

    def test_level_completes_with_joker(self):
        game = _make({"jokers_per_level": 1})
        # Play every real card in order, then the joker.
        while game.status == GameStatus.PLAYING:
            if _real_cards(game):
                card, pid = _real_cards(game)[0]
            else:
                card, pid = 0, next(pid for pid, h in game.player_hands.items() if 0 in h.cards)
            game.handle_action(pid, "play", {"card": card})
        assert game.status == GameStatus.SUCCESS
