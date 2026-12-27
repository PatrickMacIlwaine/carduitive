"""Property-style combination tests for the Classic engine.

Property: playing the public ``next_expected`` card, by whichever player
holds it, never errors and always completes the level in
``GameStatus.SUCCESS`` -- regardless of which mode flags are combined.

``_required_card`` precedence is chaos > chain (after the first play) >
median_mode > zigzag > parity_mode > filter_mode > extreme, with
parity/filter falling back to the extreme when no card matches.  The
engine guarantees the required card is always a remaining card, so this
helper does not need to know which rule fired; it only exercises the
public state the frontend would see.

Valid-completion tests deal ``starting_level: 4`` (4 cards per player on
level 1) unless a config overrides it, so stateful modes (parity
alternation, flip_every, traps, chain, chaos re-picks) actually fire
several times instead of finishing in two plays.  The traps-invalid
test deliberately omits it, because level 1 with 2 players then deals
only 2 cards in total.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import random
from dataclasses import dataclass

import pytest

from app.games.classic import ClassicCarduitive
from app.games.base import GameStatus


_MAX_PLAYS = 200
_DEFAULT_SEED = 1234


@dataclass
class MockPlayer:
    id: str
    name: str


PLAYERS_2 = [MockPlayer("p1", "Alice"), MockPlayer("p2", "Bob")]
PLAYERS_3 = [
    MockPlayer("p1", "Alice"),
    MockPlayer("p2", "Bob"),
    MockPlayer("p3", "Carol"),
]


def _start_game(config, players=PLAYERS_2, seed=_DEFAULT_SEED):
    """Start a game with ``config``, seeding first for reproducibility."""
    random.seed(seed)
    game = ClassicCarduitive("TEST", players)
    game.start_game(config)
    return game


def _remaining_cards(game):
    return [card for hand in game.player_hands.values() for card in hand.cards]


def _owner_for(game, card):
    return next(pid for pid, hand in game.player_hands.items() if card in hand.cards)


def _complete_level(game):
    """Play ``next_expected`` until the level ends; assert success.

    Bounded by ``_MAX_PLAYS`` so a broken engine fails instead of
    looping forever.  A FAILED status also breaks the loop and is then
    caught by the final assertion.
    """
    for _ in range(_MAX_PLAYS):
        if game.status != GameStatus.PLAYING:
            break
        expected = game.get_public_state()["next_expected"]
        assert expected is not None, "next_expected must not be None while PLAYING"
        assert expected in _remaining_cards(game), (
            f"next_expected {expected!r} is not a remaining card"
        )
        result = game.handle_action(_owner_for(game, expected), "play", {"card": expected})
        assert "error" not in result, result
    assert game.status == GameStatus.SUCCESS, (
        f"expected SUCCESS after <= {_MAX_PLAYS} plays, got {game.status.value}"
    )


def _start_and_complete(config, players=PLAYERS_2, seed=_DEFAULT_SEED):
    """Start a game with ``config`` and play its first level to success."""
    game = _start_game(config, players=players, seed=seed)
    assert game.status == GameStatus.PLAYING
    assert game.level == 1
    _complete_level(game)
    return game


# ---------------------------------------------------------------------------
# Single-mode presets
# ---------------------------------------------------------------------------

SINGLE_MODES = [
    ("classic", {}),
    ("reverse", {"direction": "descending"}),
    ("second-chance", {"mistakes_allowed": 1}),
    ("flip-flop", {"flip_every": 4}),
    ("parity", {"parity_mode": True}),
    ("traps", {"traps_per_level": 2}),
    ("filter-odd", {"filter_mode": "odd"}),
    ("filter-even", {"filter_mode": "even"}),
    ("filter-prime", {"filter_mode": "prime"}),
    ("filter-fibonacci", {"filter_mode": "fibonacci"}),
    ("chaos", {"chaos": True}),
    ("random-direction", {"random_direction": True}),
    ("zigzag", {"zigzag": True}),
    ("median", {"median_mode": True}),
    ("chain-gap-10", {"chain_gap": 10}),
    ("golden", {"golden_card": True}),
]


@pytest.mark.parametrize(
    "name,config",
    SINGLE_MODES,
    ids=[name for name, _ in SINGLE_MODES],
)
def test_single_mode_completes_level(name, config):
    _start_and_complete({"starting_level": 4, **config})


# ---------------------------------------------------------------------------
# Chaos paired with every other mode
# ---------------------------------------------------------------------------

CHAOS_PAIRS = [
    ("chaos+parity", {"chaos": True, "parity_mode": True}),
    ("chaos+filter-odd", {"chaos": True, "filter_mode": "odd"}),
    ("chaos+zigzag", {"chaos": True, "zigzag": True}),
    ("chaos+chain", {"chaos": True, "chain_gap": 10}),
    ("chaos+traps", {"chaos": True, "traps_per_level": 2}),
    ("chaos+flip-every", {"chaos": True, "flip_every": 2}),
    ("chaos+random-direction", {"chaos": True, "random_direction": True}),
    ("chaos+golden", {"chaos": True, "golden_card": True}),
]


@pytest.mark.parametrize(
    "name,config",
    CHAOS_PAIRS,
    ids=[name for name, _ in CHAOS_PAIRS],
)
def test_chaos_pair_completes_level(name, config):
    _start_and_complete({"starting_level": 4, **config})


# ---------------------------------------------------------------------------
# Kitchen-sink combinations, under several fixed seeds
# ---------------------------------------------------------------------------

KITCHEN_SINKS = [
    (
        "parity+flip3+traps2+filter-odd+mistakes1",
        {
            "parity_mode": True,
            "flip_every": 3,
            "traps_per_level": 2,
            "filter_mode": "odd",
            "mistakes_allowed": 1,
        },
    ),
    (
        "zigzag+flip2+golden",
        {"zigzag": True, "flip_every": 2, "golden_card": True},
    ),
    (
        "median+traps1+random-direction",
        {"median_mode": True, "traps_per_level": 1, "random_direction": True},
    ),
    (
        "chain5+parity+mistakes1",
        {"chain_gap": 5, "parity_mode": True, "mistakes_allowed": 1},
    ),
    (
        "filter-prime+chaos+golden",
        {"filter_mode": "prime", "chaos": True, "golden_card": True},
    ),
]


@pytest.mark.parametrize("seed", [1234, 42, 2024])
@pytest.mark.parametrize(
    "name,config",
    KITCHEN_SINKS,
    ids=[name for name, _ in KITCHEN_SINKS],
)
def test_kitchen_sink_completes_level(name, config, seed):
    _start_and_complete({"starting_level": 4, **config}, seed=seed)


# ---------------------------------------------------------------------------
# Three players
# ---------------------------------------------------------------------------

THREE_PLAYER_COMBOS = [
    ("classic", {}),
    ("chaos", {"chaos": True}),
    ("zigzag", {"zigzag": True}),
    ("median", {"median_mode": True}),
    ("chain5+parity+mistakes1", {"chain_gap": 5, "parity_mode": True, "mistakes_allowed": 1}),
    ("filter-prime+chaos+golden", {"filter_mode": "prime", "chaos": True, "golden_card": True}),
]


@pytest.mark.parametrize(
    "name,config",
    THREE_PLAYER_COMBOS,
    ids=[name for name, _ in THREE_PLAYER_COMBOS],
)
def test_three_players_complete_level(name, config):
    _start_and_complete(
        {"starting_level": 4, **config}, players=PLAYERS_3
    )


# ---------------------------------------------------------------------------
# cards_sorted True / False for a sample of combos
# ---------------------------------------------------------------------------

SORTED_SAMPLE = [
    ("classic", {}),
    ("parity+flip2", {"parity_mode": True, "flip_every": 2}),
    ("chaos", {"chaos": True}),
    ("zigzag", {"zigzag": True}),
    ("median", {"median_mode": True}),
    ("chain-gap-10", {"chain_gap": 10}),
    ("filter-prime", {"filter_mode": "prime"}),
]


@pytest.mark.parametrize(
    "name,config",
    SORTED_SAMPLE,
    ids=[name for name, _ in SORTED_SAMPLE],
)
@pytest.mark.parametrize("cards_sorted", [True, False])
def test_cards_sorted_and_shuffled_complete_level(name, config, cards_sorted):
    # All sample configs use the default ascending direction, so a
    # sorted hand is ascending-sorted.  The shuffled case makes no
    # order assertion: a random deal can occasionally land sorted.
    game = _start_game(
        {"starting_level": 4, "cards_sorted": cards_sorted, **config}
    )
    if cards_sorted:
        for hand in game.player_hands.values():
            assert hand.cards == sorted(hand.cards)
    _complete_level(game)


# ---------------------------------------------------------------------------
# Advance: level 1 -> level 2, completing both the same way
# ---------------------------------------------------------------------------

ADVANCE_COMBOS = [
    (
        "flip2+parity+traps2",
        {"flip_every": 2, "parity_mode": True, "traps_per_level": 2},
    ),
    (
        "chaos+random-direction",
        {"chaos": True, "random_direction": True},
    ),
    (
        "chain5+parity+mistakes1",
        {"chain_gap": 5, "parity_mode": True, "mistakes_allowed": 1},
    ),
]


@pytest.mark.parametrize(
    "name,config",
    ADVANCE_COMBOS,
    ids=[name for name, _ in ADVANCE_COMBOS],
)
def test_advance_completes_level_two(name, config):
    game = _start_game({"starting_level": 4, **config})
    assert game.level == 1
    _complete_level(game)
    assert game.level == 1

    result = game.handle_action("p1", "advance", {})
    assert "error" not in result, result
    assert game.level == 2
    assert game.status == GameStatus.PLAYING

    _complete_level(game)
    assert game.level == 2


# ---------------------------------------------------------------------------
# Invalid combinations still raise
# ---------------------------------------------------------------------------

def test_zigzag_and_median_together_rejected():
    with pytest.raises(ValueError):
        _start_game({"zigzag": True, "median_mode": True})


def test_chain_gap_zero_rejected():
    with pytest.raises(ValueError):
        _start_game({"chain_gap": 0})


def test_traps_per_level_above_total_dealt_rejected():
    # Default level 1 with 2 players deals 1 card each: 2 in total,
    # so 3 traps cannot be chosen from the dealt cards.
    with pytest.raises(ValueError):
        _start_game({"traps_per_level": 3})
