"""
HTTP integration tests for the Carduitive API using FastAPI's TestClient.

These exercise the real ASGI app (routers -> lobby_manager -> game engine)
through HTTP, with lifespan running (database tables are created against
the Postgres service, heartbeat/timer tasks start and stop with the
context manager). Unlike tests/test_backend.py and tests/test_dealing.py,
which are live-server scripts hitting http://localhost:80, these run
in-process via TestClient and need no separately started server.

TestClient feasibility verdict (probed in Docker before writing these):
TestClient works, but only with a single lifespan for the whole module.
A `with TestClient(app) as client:` runs lifespan (create_all,
heartbeat/timer tasks) successfully, and many requests can share it.
Re-entering the lifespan per test fails after the first: the asyncpg
engine's pooled connections stay bound to the previous event loop and
lifespan never disposes the engine ("cannot perform operation: another
operation is in progress"). Two *nested* TestClient context managers
fail the same way. So the fixture is module-scoped, tests stay
independent through unique lobby codes, and players are distinguished
by explicit session cookies (`lobby_<code>`) passed on every
authenticated request, extracted from the `you.session_id` in
create/join responses.

Every test uses a unique lobby code so tests never collide through the
global in-memory lobby_manager, and each start/advance pays the
routers' real 3-2-1 countdown (3 seconds).
"""

import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from fastapi.testclient import TestClient

from app.main import app


# Module scope: one lifespan for all tests in this file (see module
# docstring -- re-entering lifespan breaks on the shared asyncpg pool).
@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def _unique_code(prefix: str) -> str:
    # API validates codes as ^[A-Z0-9]{4,8}$; keep the first two
    # letters of the prefix plus six hex chars (8 total).
    return f"{prefix[:2].upper()}{uuid.uuid4().hex[:6].upper()}"


def _session_id(response, code: str) -> str:
    """Extract the caller's session id, checking it matches the cookie."""
    session_id = response.json()["you"]["session_id"]
    assert response.cookies.get(f"lobby_{code}") == session_id
    return session_id


def _create_lobby(client, code: str, player_name: str):
    response = client.post(
        "/api/lobbies", json={"code": code, "player_name": player_name}
    )
    assert response.status_code == 200, response.text
    return response, _session_id(response, code)


def _join_lobby(client, code: str, player_name: str):
    # Drop the cookie jar populated by create: presenting the host's
    # cookie here would be treated as a host re-join, not a new player.
    client.cookies.clear()
    response = client.post(
        f"/api/lobbies/{code}/join", json={"player_name": player_name}
    )
    assert response.status_code == 200, response.text
    return response, _session_id(response, code)


def _setup_two_players(client, prefix: str):
    code = _unique_code(prefix)
    _, host_session = _create_lobby(client, code, "Host")
    _, guest_session = _join_lobby(client, code, "Guest")
    return code, host_session, guest_session


def _start_game(client, code: str, session_id: str, config: dict):
    return client.post(
        f"/api/lobbies/{code}/start",
        json={"game_type": "classic", "config": config},
        cookies={f"lobby_{code}": session_id},
    )


def _get_game_state(client, code: str, session_id: str):
    response = client.get(
        f"/api/lobbies/{code}/game-state",
        cookies={f"lobby_{code}": session_id},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _play_card(client, code: str, session_id: str, card: int):
    return client.post(
        f"/api/lobbies/{code}/action",
        json={"action": "play", "data": {"card": card}},
        cookies={f"lobby_{code}": session_id},
    )


def _complete_level(client, code: str, session_ids: list[str]):
    """Play next_expected, re-fetching every player's state each round.

    next_expected is global (the extreme remaining card across all
    hands), so whichever player holds it plays it -- not necessarily
    the host. Level 1 with two players is two cards; the cap only
    guards against an infinite loop if the engine stops progressing.
    """
    for _ in range(10):
        played = False
        for session_id in session_ids:
            state = _get_game_state(client, code, session_id)
            expected = state["next_expected"]
            if expected is not None and expected in state["my_hand"]["cards"]:
                response = _play_card(client, code, session_id, expected)
                assert response.status_code == 200, response.text
                result = response.json()
                assert result["status"] in ("playing", "success"), result
                played = True
                if result["status"] == "success":
                    return result
                break
        if not played:
            raise AssertionError(
                "no player held next_expected; level did not progress"
            )
    raise AssertionError("level did not reach status 'success'")


def test_create_lobby_and_second_player_joins(client):
    code = _unique_code("API")

    create_response, host_session = _create_lobby(client, code, "Host")
    body = create_response.json()
    assert body["code"] == code
    assert body["status"] == "waiting"
    assert body["player_count"] == 1
    assert len(body["players"]) == 1
    assert body["players"][0]["name"] == "Host"
    assert body["players"][0]["is_host"] is True
    assert body["you"]["name"] == "Host"
    assert body["you"]["is_host"] is True
    assert body["you"]["id"] == body["players"][0]["id"]

    join_response, guest_session = _join_lobby(client, code, "Guest")
    body = join_response.json()
    assert guest_session != host_session
    assert body["code"] == code
    assert body["status"] == "waiting"
    assert body["player_count"] == 2
    assert [p["name"] for p in body["players"]] == ["Host", "Guest"]
    assert body["players"][0]["is_host"] is True
    assert body["players"][1]["is_host"] is False
    assert body["you"]["name"] == "Guest"
    assert body["you"]["is_host"] is False

    # Explicit cookies identify the caller on a plain GET, too.
    response = client.get(
        f"/api/lobbies/{code}", cookies={f"lobby_{code}": guest_session}
    )
    assert response.status_code == 200, response.text
    assert response.json()["you"]["name"] == "Guest"
    assert response.json()["player_count"] == 2


@pytest.mark.parametrize(
    "config,key",
    [
        ({"direction": "sideways"}, "direction"),
        ({"flip_every": 0}, "flip_every"),
        ({"filter_mode": "square"}, "filter_mode"),
        ({"traps_per_level": 101}, "traps_per_level"),
    ],
)
def test_update_config_rejects_invalid_values(client, config, key):
    code = _unique_code("CFG")
    _, host_session = _create_lobby(client, code, "Host")
    response = client.put(
        f"/api/lobbies/{code}/config",
        json={"config": config},
        cookies={f"lobby_{code}": host_session},
    )
    assert response.status_code == 400, response.text
    assert key in response.json()["detail"]


def test_update_config_accepts_valid_chaos(client):
    code = _unique_code("CFG")
    _, host_session = _create_lobby(client, code, "Host")
    response = client.put(
        f"/api/lobbies/{code}/config",
        json={"config": {"chaos": True}},
        cookies={f"lobby_{code}": host_session},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"game_config": {"chaos": True}}


def test_start_rejects_invalid_config_in_body(client):
    code = _unique_code("BAD")
    _, host_session = _create_lobby(client, code, "Host")

    for config, key in (
        ({"direction": "sideways"}, "direction"),
        ({"flip_every": 0}, "flip_every"),
    ):
        response = _start_game(client, code, host_session, config)
        assert response.status_code == 400, response.text
        assert key in response.json()["detail"]

    # Validation runs before the countdown, so the lobby is untouched.
    response = client.get(
        f"/api/lobbies/{code}", cookies={f"lobby_{code}": host_session}
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "waiting"


def test_play_next_expected_completes_level(client):
    code, host_session, guest_session = _setup_two_players(client, "WIN")
    response = _start_game(
        client,
        code,
        host_session,
        {"direction": "ascending", "mistakes_allowed": 0},
    )
    assert response.status_code == 200, response.text

    host_state = _get_game_state(client, code, host_session)
    assert host_state["status"] == "playing"
    assert host_state["level"] == 1
    assert host_state["next_expected"] is not None
    assert "my_hand" in host_state

    final = _complete_level(client, code, [host_session, guest_session])
    assert final["status"] == "success"
    assert final["level"] == 1
    # Two players, one card each on level 1.
    assert len(final["played_cards"]) == 2


def test_wrong_play_fails_level_with_no_mistakes_allowed(client):
    code, host_session, guest_session = _setup_two_players(client, "FAIL")
    response = _start_game(
        client,
        code,
        host_session,
        {"direction": "ascending", "mistakes_allowed": 0},
    )
    assert response.status_code == 200, response.text

    # Find the owner of a card that is not next_expected and play it.
    # With one card per player, exactly one hand holds the extreme.
    wrong_owner = None
    wrong_card = None
    for session_id in (host_session, guest_session):
        state = _get_game_state(client, code, session_id)
        for card in state["my_hand"]["cards"]:
            if card != state["next_expected"]:
                wrong_owner, wrong_card = session_id, card
    assert wrong_owner is not None and wrong_card is not None

    response = _play_card(client, code, wrong_owner, wrong_card)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "failed"
    assert response.json()["progression"]["available_actions"] == ["restart"]

    refetched = _get_game_state(client, code, host_session)
    assert refetched["status"] == "failed"


def test_advance_after_success_reaches_level_two(client):
    code, host_session, guest_session = _setup_two_players(client, "ADV")
    response = _start_game(
        client,
        code,
        host_session,
        {"direction": "ascending", "mistakes_allowed": 0},
    )
    assert response.status_code == 200, response.text

    final = _complete_level(client, code, [host_session, guest_session])
    assert final["status"] == "success"
    assert final["level"] == 1

    response = client.post(
        f"/api/lobbies/{code}/action",
        json={"action": "advance", "data": {}},
        cookies={f"lobby_{code}": host_session},
    )
    assert response.status_code == 200, response.text
    advanced = response.json()
    assert advanced["status"] == "playing"
    assert advanced["level"] == 2
    # Level 2 deals one more card per player than level 1.
    assert len(advanced["my_hand"]["cards"]) == 2

    refetched = _get_game_state(client, code, host_session)
    assert refetched["level"] == 2
    assert refetched["status"] == "playing"


def _return_to_lobby(client, code: str, session_id: str):
    return client.post(
        f"/api/lobbies/{code}/action",
        json={"action": "return_to_lobby", "data": {}},
        cookies={f"lobby_{code}": session_id},
    )


def test_return_to_lobby_only_host_after_finished_round(client):
    code, host_session, guest_session = _setup_two_players(client, "RTR")
    response = _start_game(
        client,
        code,
        host_session,
        {"direction": "ascending", "mistakes_allowed": 0},
    )
    assert response.status_code == 200, response.text

    # Mid-round: neither the host nor a guest may return yet.
    for session_id in (host_session, guest_session):
        response = _return_to_lobby(client, code, session_id)
        assert response.status_code == 400, response.text

    final = _complete_level(client, code, [host_session, guest_session])
    assert final["status"] == "success"

    # A finished round still requires the host.
    response = _return_to_lobby(client, code, guest_session)
    assert response.status_code == 400, response.text

    response = _return_to_lobby(client, code, host_session)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "waiting"
    assert body["current_level"] == 1
    assert "game_state" not in body

    # The lobby is back in the waiting room and the game is gone.
    response = client.get(
        f"/api/lobbies/{code}", cookies={f"lobby_{code}": host_session}
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "waiting"
    assert response.json().get("game_state") is None
