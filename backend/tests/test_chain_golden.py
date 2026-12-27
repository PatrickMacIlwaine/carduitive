"""Tests for Chain (chain_gap) and Golden (golden_card) modes, plus
timer expiry enforced on state reads via LobbyManager.get_game_state."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timedelta
from dataclasses import dataclass

import pytest

from app.games.classic import ClassicCarduitive
from app.games.base import GameStatus
from app.config_validation import validate_config
from app.lobby_manager import LobbyManager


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
        result = game.handle_action(
            _owner_for(game, expected), "play", {"card": expected}
        )
        assert "error" not in result, result
    raise AssertionError("Level did not finish within 200 plays")


# ---------------------------------------------------------------------------
# Chain
# ---------------------------------------------------------------------------

class TestChain:
    def test_defaults_off(self):
        game = _make({})
        assert game.config["chain_gap"] is None
        assert game.config["golden_card"] is False
        assert game.get_public_state()["next_expected"] == min(_remaining_cards(game))

    def test_first_play_is_normal_extreme_ascending(self):
        game = _make({"chain_gap": 10})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 10

    def test_first_play_is_normal_extreme_descending(self):
        game = _make({"chain_gap": 10, "direction": "descending"})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 35

    def test_second_play_is_nearest_within_gap_fixed_hands(self):
        game = _make({"chain_gap": 10})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        game.handle_action("p1", "play", {"card": 10})
        # Remaining [15, 20, 25, 30, 35]: distances from 10 are
        # 5, 10, 15, 20, 25 -- only 15 and 20 are within gap 10,
        # and 15 is the closest.
        assert game.get_public_state()["next_expected"] == 15
        game.handle_action("p2", "play", {"card": 15})
        # Remaining [20, 25, 30, 35]: closest to 15 within 10 is 20.
        assert game.get_public_state()["next_expected"] == 20

    def test_second_play_is_nearest_within_gap_from_real_dealt_hand(self):
        # Real dealt hand (6 cards, median_mode so the first play is
        # interior and the remaining cards sit on both sides of it).
        # Hand-compute the chain expectation from the actual remaining
        # cards instead of trusting next_expected.
        game = _make({"median_mode": True, "chain_gap": 100, "starting_level": 3})
        assert len(_remaining_cards(game)) == 6
        first = game.get_public_state()["next_expected"]
        assert first == sorted(_remaining_cards(game))[(6 - 1) // 2]
        game.handle_action(_owner_for(game, first), "play", {"card": first})
        remaining = _remaining_cards(game)
        # Nearest remaining card to `first`, ties to the lower card.
        expected = min(remaining, key=lambda c: (abs(c - first), c))
        assert game.get_public_state()["next_expected"] == expected

    def test_chain_overrides_zigzag(self):
        # First play is zigzag's highest (35). Zigzag's next would be
        # the lowest (10), but chain (gap 10) requires the remaining
        # card closest to 35 within 10: 30 (25 is also within 10 but
        # farther).
        game = _make({"zigzag": True, "chain_gap": 10})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        assert game.get_public_state()["next_expected"] == 35
        game.handle_action("p2", "play", {"card": 35})
        assert game.get_public_state()["next_expected"] == 30
        game.handle_action("p1", "play", {"card": 30})
        # Remaining [10, 15, 20, 25]: closest to 30 within 10 is 25.
        assert game.get_public_state()["next_expected"] == 25

    def test_chain_overrides_median(self):
        # Median first: sorted [5, 12, 22, 25, 30, 35, 40, 45], index
        # (8-1)//2 == 3 -> 25. After playing 25, the next median
        # would be 30, but chain (gap 6) picks the nearest remaining
        # card to 25 within 6: 22 (distance 3; 30 is distance 5).
        game = _make({"median_mode": True, "chain_gap": 6})
        _set_hands(game, [5, 22, 30, 40], [12, 25, 35, 45])
        assert game.get_public_state()["next_expected"] == 25
        game.handle_action("p2", "play", {"card": 25})
        assert game.get_public_state()["next_expected"] == 22

    def test_chain_tie_breaks_to_lower_card(self):
        # Median first is 25. Remaining cards 20 and 30 are both
        # distance 5 away (gap 10): the lower card, 20, wins.
        game = _make({"median_mode": True, "chain_gap": 10})
        _set_hands(game, [10, 20, 30, 40], [15, 25, 35, 45])
        assert game.get_public_state()["next_expected"] == 25
        game.handle_action("p2", "play", {"card": 25})
        assert game.get_public_state()["next_expected"] == 20

    def test_card_outside_gap_fails_even_if_extreme(self):
        # After zigzag+chain first play 35, the ascending extreme 10
        # is outside gap 10 of 35 (and is not the chain card 30), so
        # playing it fails even though it is the plain extreme.
        game = _make({"zigzag": True, "chain_gap": 10})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        game.handle_action("p2", "play", {"card": 35})
        assert game.get_public_state()["next_expected"] == 30
        game.handle_action("p1", "play", {"card": 10})
        assert game.status == GameStatus.FAILED

    def test_card_outside_gap_consumes_strike_instead_of_failing(self):
        game = _make({"zigzag": True, "chain_gap": 10, "mistakes_allowed": 1})
        _set_hands(game, [10, 20, 30], [15, 25, 35])
        game.handle_action("p2", "play", {"card": 35})
        game.handle_action("p1", "play", {"card": 10})
        assert game.status == GameStatus.PLAYING
        assert game.get_public_state()["mistakes_remaining"] == 0
        assert game.get_public_state()["next_expected"] == 30
        assert 10 in game.player_hands["p1"].cards
        assert game.played_cards == [35]

    def test_fallback_to_extreme_when_all_remaining_outside_gap(self):
        game = _make({"chain_gap": 5})
        _set_hands(game, [10, 90], [80])
        assert game.get_public_state()["next_expected"] == 10
        game.handle_action("p1", "play", {"card": 10})
        # Remaining [80, 90] are 70 and 80 away from 10, both outside
        # gap 5: fall back to the normal extreme (lowest).
        assert game.get_public_state()["next_expected"] == 80
        result = game.handle_action("p2", "play", {"card": 80})
        assert "error" not in result
        assert game.status == GameStatus.PLAYING
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    def test_fallback_to_zigzag_rule_when_all_remaining_outside_gap(self):
        game = _make({"zigzag": True, "chain_gap": 5})
        _set_hands(game, [10, 90], [20, 50])
        assert game.get_public_state()["next_expected"] == 90
        game.handle_action("p1", "play", {"card": 90})
        # Remaining [10, 20, 50] are all >5 away from 90: fall back
        # to zigzag's next rule (lowest).
        assert game.get_public_state()["next_expected"] == 10
        result = game.handle_action("p1", "play", {"card": 10})
        assert "error" not in result

    def test_chain_resets_on_advance(self):
        game = _make({"chain_gap": 5})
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

    def test_chain_completes_level_via_next_expected(self):
        game = _make({"zigzag": True, "chain_gap": 10, "starting_level": 4})
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS

    @pytest.mark.parametrize("bad", [0, -1, True, False, "10", 1.5])
    def test_chain_gap_validation_rejected_by_start_game(self, bad):
        with pytest.raises(ValueError, match="chain_gap"):
            _make({"chain_gap": bad})

    @pytest.mark.parametrize("value", [None, 1, 10, 100])
    def test_chain_gap_validation_accepted_by_start_game(self, value):
        assert _make({"chain_gap": value}).config["chain_gap"] == value


# ---------------------------------------------------------------------------
# Golden
# ---------------------------------------------------------------------------

class TestGolden:
    def test_playing_deck_size_grants_plus_one_with_zero_allowed(self):
        game = _make({
            "golden_card": True, "mistakes_allowed": 0, "direction": "descending"
        })
        _set_hands(game, [100, 10], [20])
        assert game.get_public_state()["mistakes_remaining"] == 0
        assert game.get_public_state()["next_expected"] == 100
        game.handle_action("p1", "play", {"card": 100})
        assert game.status == GameStatus.PLAYING
        assert game.get_public_state()["mistakes_remaining"] == 1
        golden = [a for a in game.actions if a.type == "golden"]
        assert len(golden) == 1
        assert golden[0].data["card"] == 100
        assert golden[0].data["mistakes_remaining"] == 1

    def test_golden_with_mistakes_allowed_1_goes_to_2(self):
        game = _make({
            "golden_card": True, "mistakes_allowed": 1, "direction": "descending"
        })
        _set_hands(game, [100, 10], [20])
        game.handle_action("p1", "play", {"card": 100})
        assert game.get_public_state()["mistakes_remaining"] == 2

    def test_wrong_play_after_golden_consumes_granted_strike(self):
        game = _make({
            "golden_card": True, "mistakes_allowed": 0, "direction": "descending"
        })
        _set_hands(game, [100, 10], [20])
        game.handle_action("p1", "play", {"card": 100})
        assert game.get_public_state()["mistakes_remaining"] == 1
        # Next expected is 20; playing 10 is wrong but now consumes
        # the golden strike instead of failing the level.
        game.handle_action("p1", "play", {"card": 10})
        assert game.status == GameStatus.PLAYING
        assert game.get_public_state()["mistakes_remaining"] == 0
        assert 10 in game.player_hands["p1"].cards
        # With the granted strike spent, a second wrong play fails.
        game.handle_action("p1", "play", {"card": 10})
        assert game.status == GameStatus.FAILED

    def test_non_golden_cards_grant_nothing(self):
        game = _make({"golden_card": True, "mistakes_allowed": 0})
        _set_hands(game, [10, 20], [30, 100])
        for card, pid in [(10, "p1"), (20, "p1"), (30, "p2")]:
            game.handle_action(pid, "play", {"card": card})
            assert game.get_public_state()["mistakes_remaining"] == 0
            assert not any(a.type == "golden" for a in game.actions)
        game.handle_action("p2", "play", {"card": 100})
        assert game.get_public_state()["mistakes_remaining"] == 1

    def test_golden_off_grants_nothing(self):
        game = _make({"mistakes_allowed": 0, "direction": "descending"})
        _set_hands(game, [100, 10], [20])
        game.handle_action("p1", "play", {"card": 100})
        assert game.get_public_state()["mistakes_remaining"] == 0
        assert not any(a.type == "golden" for a in game.actions)

    def test_golden_uses_configured_deck_size(self):
        game = _make({"golden_card": True, "deck_size": 10, "direction": "descending"})
        _set_hands(game, [10, 1], [2])
        game.handle_action("p1", "play", {"card": 10})
        assert game.get_public_state()["mistakes_remaining"] == 1

    def test_full_level_with_golden_completes_via_next_expected(self):
        game = _make({"golden_card": True, "mistakes_allowed": 0})
        _set_hands(game, [1, 10], [20, 100])
        _play_by_next_expected(game)
        assert game.status == GameStatus.SUCCESS
        assert game.get_public_state()["mistakes_remaining"] == 1
        assert any(a.type == "golden" and a.data["card"] == 100 for a in game.actions)

    @pytest.mark.parametrize("bad", ["yes", 1, 0, None, 1.0])
    def test_golden_card_validation_rejected_by_start_game(self, bad):
        with pytest.raises(ValueError, match="golden_card"):
            _make({"golden_card": bad})

    @pytest.mark.parametrize("value", [True, False])
    def test_golden_card_validation_accepted_by_validate_config(self, value):
        assert validate_config({"golden_card": value}) is None

    @pytest.mark.parametrize("value", [1, 0, "yes", None, 1.0])
    def test_golden_card_validation_rejected_by_validate_config(self, value):
        with pytest.raises(ValueError, match="golden_card"):
            validate_config({"golden_card": value})


# ---------------------------------------------------------------------------
# Timer expiry on reads (LobbyManager.get_game_state)
# ---------------------------------------------------------------------------

def _start_manager_game(timer_seconds=5):
    """Build a real LobbyManager/Lobby/game without a database."""
    manager = LobbyManager()
    manager.create_lobby("TIMER")
    player = manager.join_lobby("TIMER", "Alice")
    assert player is not None
    result = manager.start_game("TIMER", "classic", {
        "timer_seconds": timer_seconds,
        "deck_size": 100,
    })
    assert "error" not in result, result
    return manager, player


def _expire_game(game, seconds=10):
    game.game_start_time = datetime.now() - timedelta(seconds=seconds)


class TestTimerExpiryOnRead:
    def test_get_game_state_expires_timed_out_level(self):
        manager, _player = _start_manager_game(timer_seconds=5)
        game = manager.get_lobby("TIMER").game
        _expire_game(game)
        state = manager.get_game_state("TIMER")
        assert state["status"] == "failed"
        assert game.status == GameStatus.FAILED
        # Idempotent: a second read stays failed.
        assert manager.get_game_state("TIMER")["status"] == "failed"

    def test_player_specific_get_game_state_expires(self):
        manager, player = _start_manager_game(timer_seconds=5)
        game = manager.get_lobby("TIMER").game
        _expire_game(game)
        state = manager.get_game_state("TIMER", player.id)
        assert state["status"] == "failed"
        assert "my_hand" in state
        assert game.status == GameStatus.FAILED

    def test_get_game_state_does_not_expire_before_deadline(self):
        manager, _player = _start_manager_game(timer_seconds=15)
        game = manager.get_lobby("TIMER").game
        assert manager.get_game_state("TIMER")["status"] == "playing"
        assert game.status == GameStatus.PLAYING

    def test_get_public_state_is_pure(self):
        # The engine getter must not mutate: expiry lives in
        # LobbyManager.get_game_state, not in get_public_state.
        manager, _player = _start_manager_game(timer_seconds=5)
        game = manager.get_lobby("TIMER").game
        _expire_game(game)
        assert game.get_public_state()["status"] == "playing"
        assert game.status == GameStatus.PLAYING

    def test_successful_level_is_not_expired_on_read(self):
        manager, _player = _start_manager_game(timer_seconds=15)
        game = manager.get_lobby("TIMER").game
        while game.status == GameStatus.PLAYING:
            expected = manager.get_game_state("TIMER")["next_expected"]
            owner = next(
                pid for pid, h in game.player_hands.items() if expected in h.cards
            )
            result = manager.handle_game_action(
                "TIMER", owner, "play", {"card": expected}
            )
            assert "error" not in result, result
        assert game.status == GameStatus.SUCCESS
        _expire_game(game)
        assert manager.get_game_state("TIMER")["status"] == "success"
        assert game.status == GameStatus.SUCCESS
