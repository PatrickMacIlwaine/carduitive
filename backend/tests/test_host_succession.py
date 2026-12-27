"""Tests for host succession via LobbyManager.leave_lobby.

Covers waiting-lobby promotion (first remaining player, in join
order), non-host leaves, empty-lobby deletion, the mid-game
disconnect branch, and starting a game after promotion.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.lobby_manager import LobbyManager


def _manager_with_players(code, names):
    """Create a lobby and join ``names`` in order; first joiner is host."""
    manager = LobbyManager()
    manager.create_lobby(code)
    players = []
    for name in names:
        player = manager.join_lobby(code, name)
        assert player is not None
        players.append(player)
    return manager, players


def _hosts(lobby):
    return [p for p in lobby.players if p.is_host]


class TestHostSuccession:
    def test_host_leaves_two_player_waiting_lobby_promotes_remaining(self):
        manager, (alice, bob) = _manager_with_players("HOST2", ["Alice", "Bob"])
        lobby = manager.get_lobby("HOST2")
        assert alice.is_host is True
        assert bob.is_host is False

        assert manager.leave_lobby("HOST2", alice.id) is True

        lobby = manager.get_lobby("HOST2")
        assert lobby is not None
        assert lobby.status == "waiting"
        assert [p.id for p in lobby.players] == [bob.id]
        assert bob.is_host is True
        assert lobby.host is bob
        assert len(_hosts(lobby)) == 1

    def test_host_leaves_three_player_waiting_lobby_promotes_first_remaining(self):
        manager, (alice, bob, carol) = _manager_with_players(
            "HOST3", ["Alice", "Bob", "Carol"]
        )

        assert manager.leave_lobby("HOST3", alice.id) is True

        lobby = manager.get_lobby("HOST3")
        assert lobby is not None
        # Join order preserved; the earliest remaining player is promoted,
        # not the most recent joiner.
        assert [p.id for p in lobby.players] == [bob.id, carol.id]
        assert bob.is_host is True
        assert carol.is_host is False
        assert lobby.host is bob
        assert len(_hosts(lobby)) == 1

    def test_non_host_leaves_waiting_lobby_host_unchanged(self):
        manager, (alice, bob, carol) = _manager_with_players(
            "NONHOST", ["Alice", "Bob", "Carol"]
        )

        assert manager.leave_lobby("NONHOST", carol.id) is True

        lobby = manager.get_lobby("NONHOST")
        assert lobby is not None
        assert [p.id for p in lobby.players] == [alice.id, bob.id]
        assert alice.is_host is True
        assert bob.is_host is False
        assert lobby.host is alice
        assert len(_hosts(lobby)) == 1

    def test_last_player_leaving_deletes_lobby(self):
        manager, (alice,) = _manager_with_players("LAST1", ["Alice"])

        assert manager.leave_lobby("LAST1", alice.id) is True

        assert manager.get_lobby("LAST1") is None
        assert manager.lobby_exists("LAST1") is False

    def test_host_leaves_during_playing_stays_and_marks_disconnected(self):
        manager, (alice, bob) = _manager_with_players("PLAYING", ["Alice", "Bob"])
        result = manager.start_game(
            "PLAYING", "classic", {"deck_size": 100, "timing_mode": "relaxed"}
        )
        assert "error" not in result, result

        lobby = manager.get_lobby("PLAYING")
        assert lobby.status == "playing"
        assert lobby.game is not None
        assert alice.is_host is True

        assert manager.leave_lobby("PLAYING", alice.id) is True

        lobby = manager.get_lobby("PLAYING")
        assert lobby is not None
        assert lobby.status == "playing"
        # Player is not removed mid-game; the game tracks the disconnect.
        assert [p.id for p in lobby.players] == [alice.id, bob.id]
        assert alice.id in lobby.game.disconnected_players
        assert bob.id not in lobby.game.disconnected_players
        # No promotion mid-game: the host flag stays with the leaver.
        assert alice.is_host is True
        assert bob.is_host is False
        assert lobby.host is alice
        assert len(_hosts(lobby)) == 1

    def test_promoted_host_can_start_game(self):
        # LobbyManager.start_game takes no player/session argument (the
        # host check lives in the HTTP router), so this asserts the
        # succession state the router relies on -- the promoted player
        # is_host -- and that a game then starts for the remaining lobby.
        manager, (alice, bob) = _manager_with_players("PROMOTE", ["Alice", "Bob"])

        assert manager.leave_lobby("PROMOTE", alice.id) is True

        lobby = manager.get_lobby("PROMOTE")
        assert bob.is_host is True
        assert lobby.host is bob

        result = manager.start_game(
            "PROMOTE", "classic", {"deck_size": 100, "timing_mode": "relaxed"}
        )
        assert "error" not in result, result
        assert manager.get_lobby("PROMOTE").status == "playing"
