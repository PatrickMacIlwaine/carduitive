"""Tests for Reverse (descending) and Second Chance (mistakes_allowed) modes."""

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


def _play_correct(game, descending=False):
    while game.status == GameStatus.PLAYING:
        cards = _all_cards(game)
        card, player_id = cards[-1] if descending else cards[0]
        result = game.handle_action(player_id, "play", {"card": card})
        assert "error" not in result


class TestReverse:
    def test_hands_sorted_descending(self):
        game = _make({"direction": "descending"})
        for hand in game.player_hands.values():
            assert hand.cards == sorted(hand.cards, reverse=True)

    def test_next_expected_is_max(self):
        game = _make({"direction": "descending"})
        assert game.get_public_state()["next_expected"] == max(c for c, _ in _all_cards(game))

    def test_lowest_card_fails(self):
        game = _make({"direction": "descending"})
        card, player_id = _all_cards(game)[0]  # lowest — wrong in Reverse
        result = game.handle_action(player_id, "play", {"card": card})
        assert game.status == GameStatus.FAILED
        assert result["status"] == "failed"

    def test_level_completes_descending(self):
        game = _make({"direction": "descending"})
        _play_correct(game, descending=True)
        assert game.status == GameStatus.SUCCESS
        assert game.played_cards == sorted(game.played_cards, reverse=True)

    def test_advance_preserves_direction(self):
        game = _make({"direction": "descending"})
        _play_correct(game, descending=True)
        game.handle_action("p1", "advance", {})
        assert game.level == 2
        assert game.config["direction"] == "descending"
        _play_correct(game, descending=True)
        assert game.status == GameStatus.SUCCESS

    def test_invalid_direction_rejected(self):
        with pytest.raises(ValueError):
            _make({"direction": "sideways"})


class TestSecondChance:
    def test_wrong_play_consumes_strike_not_fail(self):
        game = _make({"mistakes_allowed": 1})
        assert game.get_public_state()["mistakes_remaining"] == 1
        card, player_id = _all_cards(game)[-1]  # highest — wrong ascending
        result = game.handle_action(player_id, "play", {"card": card})
        assert game.status == GameStatus.PLAYING
        assert result["mistakes_remaining"] == 0
        assert card in game.player_hands[player_id].cards  # card stays in hand

    def test_second_wrong_play_fails(self):
        game = _make({"mistakes_allowed": 1})
        # first mistake
        card, pid = _all_cards(game)[-1]
        game.handle_action(pid, "play", {"card": card})
        # second mistake — still wrong (hand unchanged)
        card2, pid2 = _all_cards(game)[-1]
        game.handle_action(pid2, "play", {"card": card2})
        assert game.status == GameStatus.FAILED

    def test_strikes_reset_on_advance(self):
        game = _make({"mistakes_allowed": 1})
        card, pid = _all_cards(game)[-1]
        game.handle_action(pid, "play", {"card": card})
        assert game.get_public_state()["mistakes_remaining"] == 0
        _play_correct(game)
        game.handle_action("p1", "advance", {})
        assert game.get_public_state()["mistakes_remaining"] == 1

    def test_default_zero_mistakes_behaves_as_before(self):
        game = _make({})
        card, pid = _all_cards(game)[-1]
        game.handle_action(pid, "play", {"card": card})
        assert game.status == GameStatus.FAILED

    def test_negative_mistakes_rejected(self):
        with pytest.raises(ValueError):
            _make({"mistakes_allowed": -1})
