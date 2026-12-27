"""Tests for case-insensitive player name uniqueness in LobbyManager."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from app.lobby_manager import LobbyManager


def _manager_with_alice(code="NAMES"):
    manager = LobbyManager()
    manager.create_lobby(code)
    player = manager.join_lobby(code, "Alice")
    assert player is not None
    return manager, player


class TestNameUniqueness:
    @pytest.mark.parametrize(
        "candidate", ["alice", "ALICE", "  alice  ", " Alice ", "\tALICE\n"]
    )
    def test_existing_name_blocks_case_and_whitespace_variants(self, candidate):
        manager, _player = _manager_with_alice()

        assert manager.is_name_taken("NAMES", candidate) is True

    @pytest.mark.parametrize("candidate", ["Bob", "Alicia", "Alice2"])
    def test_distinct_names_are_not_taken(self, candidate):
        manager, _player = _manager_with_alice()

        assert manager.is_name_taken("NAMES", candidate) is False

    def test_stored_whitespace_name_blocks_normalized_variant(self):
        manager = LobbyManager()
        manager.create_lobby("PADDED")
        player = manager.join_lobby("PADDED", "  Alice  ")
        assert player is not None

        assert manager.is_name_taken("PADDED", "alice") is True
        assert manager.is_name_taken("PADDED", "  ALICE  ") is True

    def test_exclude_session_id_allows_own_name_case_insensitively(self):
        manager, player = _manager_with_alice()

        assert manager.is_name_taken("NAMES", "Alice") is True
        assert (
            manager.is_name_taken(
                "NAMES", "alice", exclude_session_id=player.session_id
            )
            is False
        )
        assert (
            manager.is_name_taken(
                "NAMES", "  ALICE  ", exclude_session_id=player.session_id
            )
            is False
        )

    def test_exclude_session_id_does_not_unblock_other_players(self):
        manager, _alice = _manager_with_alice()
        bob = manager.join_lobby("NAMES", "Bob")
        assert bob is not None

        assert (
            manager.is_name_taken("NAMES", "alice", exclude_session_id=bob.session_id)
            is True
        )

    def test_missing_lobby_has_no_taken_names(self):
        assert LobbyManager().is_name_taken("NOPE", "Alice") is False
