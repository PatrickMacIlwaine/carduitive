"""Tests for LobbyManager.handle_game_action('return_to_lobby').

The action is lobby-level (the game engine does not know it): host-only,
only after a round finishes (success/failed). On success the game is
cleared and the lobby returns to 'waiting' with its config preserved.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.games.base import GameStatus
from app.lobby_manager import LobbyManager


def _manager_with_game(code="RET"):
    """Two-player lobby with a freshly started (playing) game."""
    manager = LobbyManager()
    manager.create_lobby(code)
    host = manager.join_lobby(code, "Alice")
    guest = manager.join_lobby(code, "Bob")
    assert host is not None and guest is not None
    assert host.is_host is True and guest.is_host is False
    result = manager.start_game(code, "classic", {"deck_size": 100, "timing_mode": "relaxed"})
    assert "error" not in result, result
    lobby = manager.get_lobby(code)
    assert lobby.status == "playing"
    assert lobby.game is not None
    return manager, lobby, host, guest


def _play_through_level(game):
    while game.status == GameStatus.PLAYING:
        remaining = sorted(
            (card, hand.player_id)
            for hand in game.player_hands.values()
            for card in hand.cards
        )
        card, player_id = remaining[0]
        game.handle_action(player_id, "play", {"card": card})


def _fail_level(game):
    remaining = sorted(
        (card, hand.player_id)
        for hand in game.player_hands.values()
        for card in hand.cards
    )
    # Play the highest card instead of the lowest.
    card, player_id = remaining[-1]
    game.handle_action(player_id, "play", {"card": card})


class TestReturnToLobby:
    def test_host_after_success_returns_to_waiting(self):
        manager, lobby, host, _guest = _manager_with_game()
        lobby.game_config = {"direction": "descending", "mistakes_allowed": 1}
        _play_through_level(lobby.game)
        assert lobby.game.status == GameStatus.SUCCESS

        result = manager.handle_game_action("RET", host.id, "return_to_lobby", {})

        assert result == {"ok": True}
        assert lobby.game is None
        assert lobby.status == "waiting"
        assert lobby.current_level == 1
        # Config is kept so the host can change it in Game Settings.
        assert lobby.game_config == {"direction": "descending", "mistakes_allowed": 1}
        assert any(
            msg.type == "system" and "Returned to the lobby" in msg.message
            for msg in lobby.messages
        )

    def test_host_after_failure_returns_to_waiting(self):
        manager, lobby, host, _guest = _manager_with_game()
        _fail_level(lobby.game)
        assert lobby.game.status == GameStatus.FAILED

        result = manager.handle_game_action("RET", host.id, "return_to_lobby", {})

        assert result == {"ok": True}
        assert lobby.game is None
        assert lobby.status == "waiting"
        assert lobby.current_level == 1

    def test_non_host_after_success_is_rejected(self):
        manager, lobby, _host, guest = _manager_with_game()
        _play_through_level(lobby.game)
        assert lobby.game.status == GameStatus.SUCCESS

        result = manager.handle_game_action("RET", guest.id, "return_to_lobby", {})

        assert "error" in result
        assert lobby.game is not None
        assert lobby.status == "playing"

    def test_host_mid_round_is_rejected(self):
        manager, lobby, host, _guest = _manager_with_game()
        assert lobby.game.status == GameStatus.PLAYING

        result = manager.handle_game_action("RET", host.id, "return_to_lobby", {})

        assert "error" in result
        assert lobby.game is not None
        assert lobby.status == "playing"

    def test_no_active_game_is_rejected(self):
        manager = LobbyManager()
        manager.create_lobby("IDLE")
        host = manager.join_lobby("IDLE", "Alice")
        assert host is not None

        result = manager.handle_game_action("IDLE", host.id, "return_to_lobby", {})

        assert "error" in result
        assert manager.get_lobby("IDLE").status == "waiting"

    def test_unknown_lobby_returns_none(self):
        manager = LobbyManager()
        assert manager.handle_game_action("NOPE", "p1", "return_to_lobby", {}) is None
