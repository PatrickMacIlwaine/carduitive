"""Tests for stale-lobby expiry via LobbyManager.expire_stale_lobbies."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timedelta

import pytest

from app.lobby_manager import LobbyManager


def _backdate(lobby, seconds):
    """Move a lobby's updated_at into the past."""
    lobby.updated_at = datetime.now() - timedelta(seconds=seconds)


def _waiting_manager(code="STALE"):
    manager = LobbyManager()
    manager.create_lobby(code)
    player = manager.join_lobby(code, "Alice")
    assert player is not None
    return manager, manager.get_lobby(code)


class TestStaleLobbyExpiry:
    def test_stale_waiting_lobby_expires_with_default_ttl(self):
        manager, lobby = _waiting_manager("STALE")
        _backdate(lobby, 2 * 3600)  # 2h old, default TTL is 1h

        expired = manager.expire_stale_lobbies()

        assert expired == ["STALE"]
        assert manager.get_lobby("STALE") is None
        assert manager.lobby_exists("STALE") is False

    def test_fresh_waiting_lobby_survives_default_ttl(self):
        manager, lobby = _waiting_manager("FRESH")
        # join_lobby already set updated_at to now; leave it fresh.

        expired = manager.expire_stale_lobbies()

        assert expired == []
        assert manager.get_lobby("FRESH") is not None
        assert manager.lobby_exists("FRESH") is True

    def test_custom_ttl(self):
        manager, lobby = _waiting_manager("CUSTOM")
        _backdate(lobby, 10 * 60)  # 10 minutes old

        # Survives a 1h TTL...
        assert manager.expire_stale_lobbies(ttl_seconds=3600) == []
        assert manager.lobby_exists("CUSTOM") is True

        # ...but expires under a 60s TTL.
        assert manager.expire_stale_lobbies(ttl_seconds=60) == ["CUSTOM"]
        assert manager.get_lobby("CUSTOM") is None
        assert manager.lobby_exists("CUSTOM") is False

    def test_playing_lobby_never_expires(self):
        manager = LobbyManager()
        manager.create_lobby("PLAYING")
        player = manager.join_lobby("PLAYING", "Alice")
        assert player is not None
        result = manager.start_game(
            "PLAYING", "classic", {"deck_size": 100, "timing_mode": "relaxed"}
        )
        assert "error" not in result, result

        lobby = manager.get_lobby("PLAYING")
        assert lobby.status == "playing"
        _backdate(lobby, 2 * 3600)

        assert manager.expire_stale_lobbies() == []
        assert manager.lobby_exists("PLAYING") is True

    @pytest.mark.parametrize("status", ["starting", "ended"])
    def test_non_waiting_statuses_never_expire(self, status):
        manager, lobby = _waiting_manager("NONWAITING")
        lobby.status = status
        _backdate(lobby, 2 * 3600)

        assert manager.expire_stale_lobbies() == []
        assert manager.lobby_exists("NONWAITING") is True

    def test_only_expired_waiting_codes_returned(self):
        manager = LobbyManager()
        for code in ("STALE1", "STALE2", "FRESH"):
            manager.create_lobby(code)
            assert manager.join_lobby(code, "Alice") is not None

        manager.get_lobby("STALE1").status = "waiting"
        _backdate(manager.get_lobby("STALE1"), 2 * 3600)
        _backdate(manager.get_lobby("STALE2"), 2 * 3600)

        # FRESH keeps its join-time updated_at, and a backdated
        # 'playing' lobby must also survive.
        manager.create_lobby("PLAYING")
        assert manager.join_lobby("PLAYING", "Bob") is not None
        manager.get_lobby("PLAYING").status = "playing"
        _backdate(manager.get_lobby("PLAYING"), 2 * 3600)

        expired = manager.expire_stale_lobbies()

        assert expired == ["STALE1", "STALE2"]
        assert manager.get_lobby("STALE1") is None
        assert manager.get_lobby("STALE2") is None
        assert manager.lobby_exists("STALE1") is False
        assert manager.lobby_exists("STALE2") is False
        assert manager.lobby_exists("FRESH") is True
        assert manager.lobby_exists("PLAYING") is True

    def test_expired_code_can_be_recreated(self):
        manager, lobby = _waiting_manager("REUSED")
        _backdate(lobby, 2 * 3600)

        assert manager.expire_stale_lobbies() == ["REUSED"]

        # Previously create_lobby would raise ValueError for a stale code.
        recreated = manager.create_lobby("REUSED")
        assert recreated.status == "waiting"
        assert manager.lobby_exists("REUSED") is True

    def test_no_lobbies_returns_empty_list(self):
        assert LobbyManager().expire_stale_lobbies() == []

    def test_leave_lobby_unchanged(self):
        # Regression guard: expire_stale_lobbies must not alter
        # leave_lobby; an empty waiting lobby is still deleted on leave.
        manager, _lobby = _waiting_manager("LEAVE")
        player = manager.get_lobby("LEAVE").players[0]

        assert manager.leave_lobby("LEAVE", player.id) is True
        assert manager.lobby_exists("LEAVE") is False
