"""
API-boundary validation tests for lobby codes and player names, plus
unit tests for the countdown level helper.

HTTP tests use the module-scoped TestClient pattern from
tests/test_api_integration.py: one lifespan for the whole module
(re-entering it breaks on the shared asyncpg pool), unique lobby codes
per test, and the client cookie jar cleared before joins so a host
session is never mistaken for a new player.
"""

import os
import sys
import uuid
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers.lobbies import _countdown_level


# Module scope: one lifespan for all tests in this file.
@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def _unique_code(prefix: str) -> str:
    # API validates codes as ^[A-Z0-9]{4,8}$; keep the first two
    # letters of the prefix plus six hex chars (8 total).
    return f"{prefix[:2].upper()}{uuid.uuid4().hex[:6].upper()}"


def _create_lobby(client, code: str, player_name: str = "Host"):
    response = client.post(
        "/api/lobbies", json={"code": code, "player_name": player_name}
    )
    assert response.status_code == 200, response.text
    return response


@pytest.mark.parametrize(
    "code", ["ABC", "ABCDEFGHI", "AB CD", "AB/CD", "abcde"]
)
def test_create_rejects_invalid_code(client, code):
    response = client.post(
        "/api/lobbies", json={"code": code, "player_name": "Host"}
    )
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("code", ["ABCD", "ABCDEFGH"])
def test_create_accepts_boundary_length_codes(client, code):
    response = _create_lobby(client, code)
    body = response.json()
    assert body["code"] == code
    assert body["status"] == "waiting"
    assert body["player_count"] == 1


def test_create_strips_surrounding_whitespace(client):
    response = client.post(
        "/api/lobbies",
        json={"code": "  WXYZ  ", "player_name": "  Alice  "},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code"] == "WXYZ"
    assert body["players"][0]["name"] == "Alice"


@pytest.mark.parametrize("player_name", ["", "   ", "x" * 25])
def test_create_rejects_invalid_player_name(client, player_name):
    response = client.post(
        "/api/lobbies",
        json={"code": _unique_code("VAL"), "player_name": player_name},
    )
    assert response.status_code == 422, response.text


def test_create_accepts_24_char_player_name(client):
    name = "N" * 24
    response = _create_lobby(client, _unique_code("MAX"), name)
    assert response.json()["players"][0]["name"] == name


@pytest.mark.parametrize("player_name", ["", "   ", "x" * 25])
def test_join_rejects_invalid_player_name(client, player_name):
    code = _unique_code("JIN")
    _create_lobby(client, code)
    # Drop the host's cookie so this is treated as a new player.
    client.cookies.clear()
    response = client.post(
        f"/api/lobbies/{code}/join", json={"player_name": player_name}
    )
    assert response.status_code == 422, response.text


def test_join_accepts_24_char_player_name(client):
    code = _unique_code("J24")
    _create_lobby(client, code)
    client.cookies.clear()
    name = "M" * 24
    response = client.post(
        f"/api/lobbies/{code}/join", json={"player_name": name}
    )
    assert response.status_code == 200, response.text
    assert response.json()["you"]["name"] == name


def _fake_game(level, config=None):
    game = SimpleNamespace(level=level)
    if config is not None:
        game.config = config
    return game


@pytest.mark.parametrize(
    "lobby,action,expected",
    [
        # advance: next level from the game when present.
        (
            SimpleNamespace(game=_fake_game(1), current_level=1),
            "advance",
            2,
        ),
        (
            SimpleNamespace(game=_fake_game(2), current_level=2),
            "advance",
            3,
        ),
        # advance: fall back to current_level when there is no game.
        (
            SimpleNamespace(game=None, current_level=3),
            "advance",
            4,
        ),
        (SimpleNamespace(game=None, current_level=None), "advance", 2),
        (SimpleNamespace(game=None), "advance", 2),
        # restart: hardcore via lobby.game_config.
        (
            SimpleNamespace(
                game=_fake_game(3),
                game_config={"failure_mode": "hardcore"},
                current_level=3,
            ),
            "restart",
            1,
        ),
        # restart: hardcore via game.config only.
        (
            SimpleNamespace(
                game=_fake_game(3, {"failure_mode": "hardcore"}),
                game_config={},
                current_level=3,
            ),
            "restart",
            1,
        ),
        (
            SimpleNamespace(
                game=_fake_game(3, {"failure_mode": "hardcore"}),
                current_level=3,
            ),
            "restart",
            1,
        ),
        # restart: forgiving keeps the current level.
        (
            SimpleNamespace(
                game=_fake_game(3, {"failure_mode": "forgiving"}),
                game_config={},
                current_level=3,
            ),
            "restart",
            3,
        ),
        (
            SimpleNamespace(game=_fake_game(3), game_config={}, current_level=3),
            "restart",
            3,
        ),
        (
            SimpleNamespace(game=None, game_config={}, current_level=4),
            "restart",
            4,
        ),
        (SimpleNamespace(game=None, game_config={}, current_level=None), "restart", 1),
        # restart: lobby.game_config takes precedence over game.config.
        (
            SimpleNamespace(
                game=_fake_game(3, {"failure_mode": "hardcore"}),
                game_config={"failure_mode": "forgiving"},
                current_level=3,
            ),
            "restart",
            3,
        ),
        (
            SimpleNamespace(
                game=_fake_game(3, {"failure_mode": "forgiving"}),
                game_config={"failure_mode": "hardcore"},
                current_level=3,
            ),
            "restart",
            1,
        ),
    ],
    ids=[
        "advance-with-game-level-1",
        "advance-with-game-level-2",
        "advance-no-game-current-level",
        "advance-no-game-no-current-level",
        "advance-no-game-missing-current-level",
        "restart-hardcore-game-config",
        "restart-hardcore-game-config-empty-lobby-config",
        "restart-hardcore-game-config-missing-lobby-config",
        "restart-forgiving-game-config",
        "restart-default-forgiving",
        "restart-forgiving-no-game",
        "restart-forgiving-no-game-no-current-level",
        "restart-lobby-config-forgiving-wins",
        "restart-lobby-config-hardcore-wins",
    ],
)
def test_countdown_level(lobby, action, expected):
    assert _countdown_level(lobby, action) == expected
