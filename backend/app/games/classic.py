from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field
import random
from datetime import datetime

from app.games.base import Game, GameStatus


@dataclass
class PlayerHand:
    """Private hand for a player"""
    player_id: str
    cards: List[int] = field(default_factory=list)
    cards_played: List[int] = field(default_factory=list)
    
    @property
    def card_count(self) -> int:
        return len(self.cards)


class ClassicCarduitive(Game):
    """
    Classic Carduitive game implementation.
    Cooperative card sequencing game.
    """
    
    # Default configuration
    DEFAULT_CONFIG = {
        "starting_level": 1,
        "cards_per_player_per_level": 1,  # Increases by 1 each level
        "deck_size": 100,
        "min_card_value": 1,
        "max_card_value": 100,
        "timing_mode": "relaxed",  # relaxed, timed, speedrun
        "failure_mode": "forgiving",  # forgiving (restart current level), hardcore (restart at level 1)
        "cards_sorted": True,  # True = hand sorted ascending, False = random order
        "timer_seconds": None,  # None = no timer, int = seconds per level
        "allow_undo": False,
        "strict_order": True,
        "direction": "ascending",  # "ascending" (play lowest) or "descending" (play highest)
        "mistakes_allowed": 0,  # wrong plays tolerated before the level fails
        "flip_every": None,  # None = off, int >= 1 = flip direction every N successful plays
        "parity_mode": False,  # alternate even/odd required cards, starting with even
        "zigzag": False,  # alternate highest/lowest required card, starting with highest
        "median_mode": False,  # required card is the lower median of remaining cards
        "traps_per_level": 0,  # hidden trap cards that flip direction when played
        "filter_mode": "all",  # "all" | "odd" | "even" | "prime" | "fibonacci"
        "chaos": False,  # required card is a random remaining card (chaos_target)
        "random_direction": False,  # re-randomize direction after every successful play
        "chain_gap": None,  # None = off, int >= 1 = chain to nearest card within this distance
        "snake": False,  # after first play, smallest remaining card greater than last played (wrap to smallest)
        "golden_card": False,  # playing the deck_size card grants +1 mistake
        "runner_up": False,  # required card is the second-lowest remaining card
        "parity_flip": False,  # first play lowest; then even last -> highest, odd last -> lowest
        "ghost_median": False,  # first play lowest; then closest remaining to lower median of played cards
    }
    
    def __init__(self, lobby_code: str, players: List[Any]):
        super().__init__(lobby_code, players)
        
        # Game state
        self.level: int = 1
        self.current_level_start: int = 1
        self.played_cards: List[int] = []
        self.deck: List[int] = []
        self.player_hands: Dict[str, PlayerHand] = {}
        self.current_player_index: int = 0  # For turn-based mode
        self.attempts: int = 0
        self.max_level_reached: int = 0
        self.game_start_time: Optional[datetime] = None
        self._deck_conquered: bool = False
        
        # Disconnected player tracking
        self.disconnected_players: Set[str] = set()
        self.mistakes_remaining: int = 0

        # Crazy-mode state (reset in start_game)
        self.current_direction: str = "ascending"
        self.flip_counter: int = 0
        self.next_parity: str = "even"
        self.zigzag_high_next: bool = True
        self.traps: Set[int] = set()
        self.traps_triggered: int = 0
        self.chaos_target: Optional[int] = None
        self._prime_set: Set[int] = set()
        self._fibonacci_set: Set[int] = set()
        self._filter_sets_deck_size: Optional[int] = None

    def _extreme(self, cards: List[int]) -> Optional[int]:
        """The card that must be played next: lowest ascending, highest descending."""
        if not cards:
            return None
        return max(cards) if self.current_direction == "descending" else min(cards)

    def _flip_direction(self) -> None:
        self.current_direction = (
            "descending" if self.current_direction == "ascending" else "ascending"
        )

    @staticmethod
    def _primes_up_to(limit: int) -> Set[int]:
        if limit < 2:
            return set()
        is_prime = [True] * (limit + 1)
        is_prime[0] = is_prime[1] = False
        for p in range(2, int(limit ** 0.5) + 1):
            if is_prime[p]:
                for multiple in range(p * p, limit + 1, p):
                    is_prime[multiple] = False
        return {n for n, prime in enumerate(is_prime) if prime}

    @staticmethod
    def _fibonacci_up_to(limit: int) -> Set[int]:
        result: Set[int] = set()
        a, b = 1, 1
        while a <= limit:
            result.add(a)
            a, b = b, a + b
        return result

    def _ensure_filter_sets(self) -> None:
        """Precompute prime/fibonacci sets for 1..deck_size (cached per size)."""
        deck_size = self.config.get("deck_size", 100)
        if self._filter_sets_deck_size != deck_size:
            self._prime_set = self._primes_up_to(deck_size)
            self._fibonacci_set = self._fibonacci_up_to(deck_size)
            self._filter_sets_deck_size = deck_size

    def _passes_filter(self, card: int) -> bool:
        mode = self.config.get("filter_mode", "all")
        if mode == "odd":
            return card % 2 == 1
        if mode == "even":
            return card % 2 == 0
        if mode == "prime":
            self._ensure_filter_sets()
            return card in self._prime_set
        if mode == "fibonacci":
            self._ensure_filter_sets()
            return card in self._fibonacci_set
        return True  # "all"

    def _pick_chaos_target(self, cards: List[int]) -> None:
        self.chaos_target = random.choice(cards) if cards else None

    def _chain_card(self, cards: List[int]) -> Optional[int]:
        """Chain candidate, or None if chain does not apply / has no candidate.

        Only applies after the first successful play (``played_cards``
        non-empty) and only to remaining cards within ``chain_gap`` of
        the last played card. Ties break to the lower card.
        """
        chain_gap = self.config.get("chain_gap")
        if chain_gap is None or not self.played_cards:
            return None
        last_played = self.played_cards[-1]
        candidates = [c for c in cards if abs(c - last_played) <= chain_gap]
        if not candidates:
            return None
        return min(candidates, key=lambda c: (abs(c - last_played), c))

    def _snake_card(self, cards: List[int]) -> Optional[int]:
        """Snake candidate, or None if snake does not apply.

        Only applies after the first successful play (``played_cards``
        non-empty). The required card is the smallest remaining card
        strictly greater than the last played card; if no remaining
        card is greater, wrap around to the smallest remaining card.
        Snake ignores ``direction`` (always ascending semantics).
        """
        if not self.config.get("snake") or not self.played_cards:
            return None
        last_played = self.played_cards[-1]
        greater = [c for c in cards if c > last_played]
        return min(greater) if greater else min(cards)

    def _runner_up_card(self, cards: List[int]) -> Optional[int]:
        """Second-lowest remaining card (the lowest itself if only one remains)."""
        if not self.config.get("runner_up") or not cards:
            return None
        ordered = sorted(cards)
        return ordered[1] if len(ordered) > 1 else ordered[0]

    def _parity_flip_card(self, cards: List[int]) -> Optional[int]:
        """First play: lowest remaining. After that, even last -> highest,
        odd last -> lowest."""
        if not self.config.get("parity_flip") or not cards:
            return None
        if not self.played_cards:
            return min(cards)
        return max(cards) if self.played_cards[-1] % 2 == 0 else min(cards)

    def _ghost_median_card(self, cards: List[int]) -> Optional[int]:
        """First play: lowest remaining. After that, the remaining card
        closest to the lower median of the cards already played.
        Ties break to the lower card."""
        if not self.config.get("ghost_median") or not cards:
            return None
        if not self.played_cards:
            return min(cards)
        median_played = sorted(self.played_cards)[(len(self.played_cards) - 1) // 2]
        return min(cards, key=lambda c: (abs(c - median_played), c))

    def _required_card(self, cards: List[int]) -> Optional[int]:
        """The card that must be played next.

        Precedence: chaos > snake > chain > runner_up > parity_flip >
        ghost_median > median_mode > zigzag > parity_mode >
        filter_mode > plain extreme. Snake and chain only apply after
        the first successful play; otherwise fall through to the normal
        rule below. Chain additionally only applies when a remaining
        card is within ``chain_gap`` of the last played card.
        parity_flip and ghost_median apply the plain lowest rule for
        the first play and only diverge afterwards. parity_mode takes
        precedence over filter_mode when both are set; filter_mode is
        only consulted when parity_mode is off. For both parity_mode
        and filter_mode, if no remaining card matches, fall back to
        the extreme among all remaining cards.
        """
        if not cards:
            return None
        if self.config.get("chaos"):
            # Keep the target valid even if hands were changed externally:
            # re-pick only when the current target is no longer remaining.
            if self.chaos_target not in cards:
                self._pick_chaos_target(cards)
            return self.chaos_target
        snake_card = self._snake_card(cards)
        if snake_card is not None:
            return snake_card
        chain_card = self._chain_card(cards)
        if chain_card is not None:
            return chain_card
        runner_up_card = self._runner_up_card(cards)
        if runner_up_card is not None:
            return runner_up_card
        parity_flip_card = self._parity_flip_card(cards)
        if parity_flip_card is not None:
            return parity_flip_card
        ghost_median_card = self._ghost_median_card(cards)
        if ghost_median_card is not None:
            return ghost_median_card
        if self.config.get("median_mode"):
            return sorted(cards)[(len(cards) - 1) // 2]
        if self.config.get("zigzag"):
            return max(cards) if self.zigzag_high_next else min(cards)
        if self.config.get("parity_mode"):
            parity_cards = [
                c for c in cards if (c % 2 == 0) == (self.next_parity == "even")
            ]
            if parity_cards:
                return self._extreme(parity_cards)
        elif self.config.get("filter_mode", "all") != "all":
            filtered_cards = [c for c in cards if self._passes_filter(c)]
            if filtered_cards:
                return self._extreme(filtered_cards)
        return self._extreme(cards)
        
    def handle_player_disconnect(self, player_id: str):
        """Mark player as disconnected"""
        self.disconnected_players.add(player_id)
        self.log_action("disconnect", player_id, {"timestamp": datetime.now().isoformat()})
        
    def handle_player_reconnect(self, player_id: str):
        """Mark player as reconnected"""
        if player_id in self.disconnected_players:
            self.disconnected_players.discard(player_id)
            self.log_action("reconnect", player_id, {"timestamp": datetime.now().isoformat()})
    
    def get_remaining_time(self) -> Optional[float]:
        """Returns seconds remaining, or None if no timer configured."""
        timer_seconds = self.config.get("timer_seconds")
        if not timer_seconds or not self.game_start_time:
            return None
        elapsed = (datetime.now() - self.game_start_time).total_seconds()
        return max(0.0, timer_seconds - elapsed)

    def is_timed_out(self) -> bool:
        remaining = self.get_remaining_time()
        return remaining is not None and remaining <= 0

    def get_game_type(self) -> str:
        return "classic"
    
    def start_game(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Start a new game or level.
        Deals cards to all players.
        """
        # Merge provided config with defaults
        self.config = {**self.DEFAULT_CONFIG, **config}
        self._deck_conquered = False

        if self.config.get("direction") not in ("ascending", "descending"):
            raise ValueError(f"Invalid direction: {self.config.get('direction')!r}")
        if not isinstance(self.config.get("mistakes_allowed"), int) or self.config["mistakes_allowed"] < 0:
            raise ValueError("mistakes_allowed must be a non-negative integer")
        flip_every = self.config.get("flip_every")
        if flip_every is not None and (
            isinstance(flip_every, bool)
            or not isinstance(flip_every, int)
            or flip_every < 1
        ):
            raise ValueError("flip_every must be None or a positive integer")
        if not isinstance(self.config.get("parity_mode"), bool):
            raise ValueError("parity_mode must be a boolean")
        if not isinstance(self.config.get("zigzag"), bool):
            raise ValueError("zigzag must be a boolean")
        if not isinstance(self.config.get("median_mode"), bool):
            raise ValueError("median_mode must be a boolean")
        if self.config.get("zigzag") and self.config.get("median_mode"):
            raise ValueError("zigzag and median_mode cannot both be enabled")
        if self.config.get("filter_mode") not in (
            "all",
            "odd",
            "even",
            "prime",
            "fibonacci",
        ):
            raise ValueError(f"Invalid filter_mode: {self.config.get('filter_mode')!r}")
        if not isinstance(self.config.get("chaos"), bool):
            raise ValueError("chaos must be a boolean")
        if not isinstance(self.config.get("random_direction"), bool):
            raise ValueError("random_direction must be a boolean")
        if not isinstance(self.config.get("snake"), bool):
            raise ValueError("snake must be a boolean")
        chain_gap = self.config.get("chain_gap")
        if chain_gap is not None and (
            isinstance(chain_gap, bool)
            or not isinstance(chain_gap, int)
            or chain_gap < 1
        ):
            raise ValueError("chain_gap must be None or a positive integer")
        if self.config.get("snake") and chain_gap is not None:
            raise ValueError("snake and chain_gap cannot both be enabled")
        for flag in ("runner_up", "parity_flip", "ghost_median"):
            if not isinstance(self.config.get(flag), bool):
                raise ValueError(f"{flag} must be a boolean")
        enabled_new_modes = [
            flag
            for flag in ("runner_up", "parity_flip", "ghost_median")
            if self.config.get(flag)
        ]
        if len(enabled_new_modes) > 1:
            raise ValueError(
                "runner_up, parity_flip and ghost_median cannot be combined"
            )
        if enabled_new_modes:
            enabled_mode = enabled_new_modes[0]
            for forbidden, forbidden_value in (
                ("median_mode", self.config.get("median_mode")),
                ("zigzag", self.config.get("zigzag")),
                ("snake", self.config.get("snake")),
                ("chaos", self.config.get("chaos")),
                ("parity_mode", self.config.get("parity_mode")),
            ):
                if forbidden_value:
                    raise ValueError(
                        f"{enabled_mode} cannot be combined with {forbidden}"
                    )
            if chain_gap is not None:
                raise ValueError(f"{enabled_mode} cannot be combined with chain_gap")
            if self.config.get("filter_mode", "all") != "all":
                raise ValueError(
                    f"{enabled_mode} cannot be combined with filter_mode"
                )
        if not isinstance(self.config.get("golden_card"), bool):
            raise ValueError("golden_card must be a boolean")
        self.mistakes_remaining = self.config["mistakes_allowed"]

        # Reset state for new game/level
        self.played_cards = []
        self.current_player_index = 0
        self.attempts += 1
        self.game_start_time = datetime.now()
        self.current_direction = self.config["direction"]
        self.flip_counter = 0
        self.next_parity = "even"
        self.zigzag_high_next = True
        self.traps = set()
        self.traps_triggered = 0
        self.chaos_target = None

        # Calculate how many cards each player gets this level
        cards_per_player = (
            self.config["starting_level"] + 
            (self.level - 1) * self.config["cards_per_player_per_level"]
        )
        
        # Calculate total cards needed (must include 1 to total_cards_needed for winnable game)
        total_cards_needed = cards_per_player * len(self.players)
        deck_size = self.config["deck_size"]
        
        if total_cards_needed > deck_size:
            raise ValueError(
                f"Not enough cards in deck. Need {total_cards_needed}, "
                f"have {deck_size}"
            )

        self._ensure_filter_sets()

        traps_per_level = self.config.get("traps_per_level", 0)
        if (
            isinstance(traps_per_level, bool)
            or not isinstance(traps_per_level, int)
            or not 0 <= traps_per_level <= total_cards_needed
        ):
            raise ValueError(
                "traps_per_level must be an integer between 0 and the total cards dealt"
            )

        # Create a full deck of 1-100 and deal randomly from it
        # Game is winnable because any card can be played first (ascending order only)
        full_deck = list(range(1, deck_size + 1))
        random.shuffle(full_deck)
        
        # Deal cards to players from the shuffled full deck
        self.player_hands = {}
        card_index = 0
        for player in self.players:
            hand = PlayerHand(player_id=player.id)
            for _ in range(cards_per_player):
                if card_index < len(full_deck):
                    hand.cards.append(full_deck[card_index])
                    card_index += 1
            if self.config.get("cards_sorted", True):
                hand.cards.sort(reverse=self.config.get("direction") == "descending")
            self.player_hands[player.id] = hand

        # Pick hidden trap cards among the dealt cards (never exposed until played)
        if traps_per_level > 0:
            dealt_cards = [
                card for hand in self.player_hands.values() for card in hand.cards
            ]
            self.traps = set(random.sample(dealt_cards, traps_per_level))

        if self.config.get("chaos"):
            dealt_cards = [
                card for hand in self.player_hands.values() for card in hand.cards
            ]
            self._pick_chaos_target(dealt_cards)

        # Store remaining deck for future levels
        self.deck = full_deck[card_index:]
        random.shuffle(self.deck)
        
        # Update status
        self.status = GameStatus.PLAYING
        
        # Log game start
        self.log_action("start", "system", {
            "level": self.level,
            "cards_per_player": cards_per_player,
            "total_cards": total_cards_needed,
            "player_count": len(self.players)
        })
        
        # Return public state
        return self.get_public_state()
    
    def handle_action(self, player_id: str, action: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle player actions:
        - 'play': Play a card
        - 'pass': Pass turn
        - 'advance': Advance to next level (after success)
        - 'restart': Restart current level (after failure)
        """
        # Check if this is a progression action
        if action == "advance":
            return self._handle_advance()
        elif action == "restart":
            return self._handle_restart()
        elif action == "timeout":
            return self._handle_timeout()
        
        # Regular gameplay actions
        if self.status not in [GameStatus.PLAYING, GameStatus.WAITING]:
            # Allow progression actions even if game not in "playing" state
            if action in ["play", "pass"]:
                return {"error": "Game not in progress", "status": self.status.value}
        
        if action == "play":
            return self._handle_play(player_id, data.get("card"))
        elif action == "pass":
            return self._handle_pass(player_id)
        else:
            return {"error": f"Unknown action: {action}"}
    
    def _handle_advance(self) -> Dict[str, Any]:
        """Advance to next level after success"""
        if self.status != GameStatus.SUCCESS:
            return {"error": "Can only advance after successful level completion"}

        # If the next level would need more cards than the deck holds,
        # the deck is conquered: end the run gracefully instead of
        # letting start_game raise ValueError.
        next_level = self.level + 1
        cards_per_player_next = (
            self.config.get("starting_level", self.DEFAULT_CONFIG["starting_level"])
            + (next_level - 1)
            * self.config.get(
                "cards_per_player_per_level",
                self.DEFAULT_CONFIG["cards_per_player_per_level"],
            )
        )
        total_cards_next = cards_per_player_next * len(self.players)
        deck_size = self.config.get("deck_size", self.DEFAULT_CONFIG["deck_size"])
        if total_cards_next > deck_size:
            self.status = GameStatus.SUCCESS
            self._deck_conquered = True
            self.log_action("deck_conquered", "system", {
                "level": self.level,
                "next_level": next_level,
                "total_cards_needed": total_cards_next,
                "deck_size": deck_size,
            })
            return self.get_public_state()

        self.level += 1
        self.log_action("advance", "system", {"new_level": self.level})

        # Restart game with new level
        return self.start_game(self.config)

    def _handle_restart(self) -> Dict[str, Any]:
        """Restart after failure — level depends on failure_mode config"""
        if self.status == GameStatus.SUCCESS and getattr(self, "_deck_conquered", False):
            # Completed run, not a failure: always restart at level 1,
            # regardless of failure_mode.
            self.level = 1
            self.log_action("restart", "system", {"level": self.level})
            return self.start_game(self.config)

        if self.status != GameStatus.FAILED:
            return {"error": "Can only restart after level failure"}

        if self.config.get("failure_mode") == "hardcore":
            self.level = 1

        self.log_action("restart", "system", {"level": self.level})

        return self.start_game(self.config)
    
    def _handle_timeout(self) -> Dict[str, Any]:
        """Handle level timeout — treat as failure"""
        if self.status != GameStatus.PLAYING:
            return {"error": "Game not in progress"}

        self.status = GameStatus.FAILED
        self.log_action("timeout", "system", {"level": self.level})
        return self.get_public_state()

    def _handle_play(self, player_id: str, card: Optional[int]) -> Dict[str, Any]:
        """Handle a player playing a card"""
        # Check timer before processing
        if self.is_timed_out():
            return self._handle_timeout()

        # Validate card
        if card is None:
            return {"error": "No card specified"}
        
        hand = self.player_hands.get(player_id)
        if not hand:
            return {"error": "Player not in game"}
        
        if card not in hand.cards:
            return {"error": "Card not in player's hand"}
        
        # Check if card can be played
        # Must play the LOWEST remaining card across ALL players (static game logic)
        all_remaining_cards = []
        for h in self.player_hands.values():
            all_remaining_cards.extend(h.cards)
        
        if not all_remaining_cards:
            return {"error": "No cards remaining"}

        min_card = self._required_card(all_remaining_cards)

        if card != min_card:
            if self.mistakes_remaining > 0:
                self.mistakes_remaining -= 1
                self.log_action("mistake", player_id, {
                    "card": card,
                    "expected": min_card,
                    "level": self.level,
                    "mistakes_remaining": self.mistakes_remaining,
                })
                return self.get_public_state()
            # Wrong card - must play the extreme
            self.status = GameStatus.FAILED
            self.log_action("fail", player_id, {
                "card": card,
                "expected": min_card,
                "level": self.level
            })
            return self.get_public_state()
        
        # Card is valid - play it
        hand.cards.remove(card)
        hand.cards_played.append(card)
        self.played_cards.append(card)
        
        self.log_action("play", player_id, {
            "card": card,
            "cards_remaining": hand.card_count
        })

        # Golden card: successfully playing the deck_size card grants a
        # free strike, even when no mistakes were allowed. The card is
        # dealt at most once per level, so this fires at most once.
        if self.config.get("golden_card") and card == self.config.get("deck_size", 100):
            self.mistakes_remaining += 1
            self.log_action("golden", player_id, {
                "card": card,
                "level": self.level,
                "mistakes_remaining": self.mistakes_remaining,
            })

        # Successful play only: traps, parity and flip_every state advance here.
        # Trap card: flip direction for the rest of the level.
        if card in self.traps:
            self.traps.discard(card)
            self.traps_triggered += 1
            self._flip_direction()
            self.log_action("trap", player_id, {
                "card": card,
                "level": self.level,
                "direction": self.current_direction,
            })

        if self.config.get("parity_mode"):
            self.next_parity = "odd" if self.next_parity == "even" else "even"

        if self.config.get("zigzag"):
            self.zigzag_high_next = not self.zigzag_high_next

        flip_every = self.config.get("flip_every")
        if flip_every is not None:
            self.flip_counter += 1
            if self.flip_counter >= flip_every:
                self.flip_counter = 0
                self._flip_direction()

        # Independent of traps/flip_every: re-randomize direction on
        # every successful play (may stay the same).
        if self.config.get("random_direction"):
            self.current_direction = random.choice(["ascending", "descending"])

        # Re-pick the chaos target from cards still remaining after this play.
        if self.config.get("chaos"):
            remaining = [
                remaining_card
                for remaining_hand in self.player_hands.values()
                for remaining_card in remaining_hand.cards
            ]
            self._pick_chaos_target(remaining)

        # Check if level complete (wait for disconnected players to return)
        total_cards_remaining = sum(
            h.card_count for h in self.player_hands.values()
        )
        
        if total_cards_remaining == 0:
            # Level complete!
            self.status = GameStatus.SUCCESS
            if self.level > self.max_level_reached:
                self.max_level_reached = self.level
            
            self.log_action("level_complete", "system", {
                "level": self.level,
                "cards_played": len(self.played_cards)
            })
        
        # Move to next player (for turn-based mode)
        self.current_player_index = (self.current_player_index + 1) % len(self.players)
        
        return self.get_public_state()
    
    def _handle_pass(self, player_id: str) -> Dict[str, Any]:
        """Handle a player passing their turn"""
        self.log_action("pass", player_id, {})
        
        # Move to next player
        self.current_player_index = (self.current_player_index + 1) % len(self.players)
        
        return self.get_public_state()
    
    def advance_level(self) -> Dict[str, Any]:
        """Advance to next level (called after success)"""
        self.level += 1
        return self.start_game(self.config)
    
    def restart_level(self) -> Dict[str, Any]:
        """Restart current level (called after failure)"""
        return self.start_game(self.config)
    
    def get_public_state(self) -> Dict[str, Any]:
        """
        Get game state visible to all players.
        Excludes private card values.
        """
        # Calculate the extreme remaining card across ALL players
        all_remaining = []
        for h in self.player_hands.values():
            all_remaining.extend(h.cards)

        min_remaining = self._required_card(all_remaining)

        state = {
            "game_type": self.get_game_type(),
            "status": self.status.value,
            "level": self.level,
            "played_cards": self.played_cards,
            "last_played": self.played_cards[-1] if self.played_cards else None,
            "next_expected": min_remaining,
            "attempts": self.attempts,
            "mistakes_remaining": self.mistakes_remaining,
            "max_level_reached": self.max_level_reached,
            "current_direction": self.current_direction,
            "traps_triggered": self.traps_triggered,
            "player_hands": {
                player_id: {
                    "card_count": hand.card_count,
                    "cards_played": hand.cards_played
                }
                for player_id, hand in self.player_hands.items()
            },
            "current_player_index": self.current_player_index,
            "config": self.config,
        }

        if self.config.get("parity_mode"):
            state["next_parity"] = self.next_parity

        if self.config.get("zigzag"):
            state["zigzag_next"] = "highest" if self.zigzag_high_next else "lowest"

        # Add progression controls when game is not playing
        if self.status in (GameStatus.SUCCESS, GameStatus.FAILED):
            player_name_map = {p.id: p.name for p in self.players}

            # Only include actions from the current level (after the last "start")
            current_level_actions = self.actions
            for i in range(len(self.actions) - 1, -1, -1):
                if self.actions[i].type == "start":
                    current_level_actions = self.actions[i + 1:]
                    break

            play_history = [
                {
                    "player_id": a.player_id,
                    "player_name": player_name_map.get(a.player_id, "Unknown"),
                    "card": a.data["card"],
                }
                for a in current_level_actions
                if a.type == "play"
            ]

        if self.status == GameStatus.SUCCESS:
            if getattr(self, "_deck_conquered", False):
                state["progression"] = {
                    "available_actions": ["restart"],
                    "message": "🏆 Deck conquered! You reached the highest possible level.",
                    "next_level": None,
                    "play_history": [],
                }
            else:
                state["progression"] = {
                    "available_actions": ["advance"],
                    "message": f"🎉 Level {self.level} complete! Ready for Level {self.level + 1}?",
                    "next_level": self.level + 1,
                    "play_history": play_history,
                }
        elif self.status == GameStatus.FAILED:

            # Check if this was a timeout or a wrong card
            timeout_action = next(
                (a for a in reversed(self.actions) if a.type == "timeout"),
                None,
            )
            is_timeout = timeout_action is not None and (
                not any(a.type == "fail" and a.timestamp > timeout_action.timestamp for a in self.actions)
            )

            failure = None
            if not is_timeout:
                fail_action = next(
                    (a for a in reversed(self.actions) if a.type == "fail"),
                    None,
                )
                if fail_action:
                    failure = {
                        "player_id": fail_action.player_id,
                        "player_name": player_name_map.get(fail_action.player_id, "Unknown"),
                        "card_played": fail_action.data["card"],
                        "card_expected": fail_action.data["expected"],
                    }

            # Reveal all players' remaining cards on failure
            state["player_hands"] = {
                player_id: {
                    "card_count": hand.card_count,
                    "cards_played": hand.cards_played,
                    "cards": hand.cards,
                }
                for player_id, hand in self.player_hands.items()
            }

            restart_level = 1 if self.config.get("failure_mode") == "hardcore" else self.level
            if is_timeout:
                restart_msg = f"⏰ Time's up! Level {self.level} failed."
                if restart_level != self.level:
                    restart_msg = "⏰ Time's up! Back to Level 1!"
            elif restart_level == self.level:
                restart_msg = f"💥 Wrong card! Try Level {self.level} again?"
            else:
                restart_msg = "💥 Wrong card! Back to Level 1!"

            state["progression"] = {
                "available_actions": ["restart"],
                "message": restart_msg,
                "restart_level": restart_level,
                "play_history": play_history,
                "failure": failure,
                "is_timeout": is_timeout,
            }

        return state
    
    def get_player_state(self, player_id: str) -> Dict[str, Any]:
        """
        Get game state for a specific player.
        Includes their private hand.
        """
        public_state = self.get_public_state()
        
        # Add player's private hand
        hand = self.player_hands.get(player_id)
        if hand:
            public_state["my_hand"] = {
                "cards": hand.cards,
                "cards_played": hand.cards_played
            }
        
        # Add actions history
        public_state["recent_actions"] = [
            {
                "type": a.type,
                "player_id": a.player_id,
                "data": a.data,
                "timestamp": a.timestamp.isoformat()
            }
            for a in self.actions[-20:]  # Last 20 actions
        ]
        
        return public_state
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize full game state"""
        return {
            **super().to_dict(),
            "level": self.level,
            "played_cards": self.played_cards,
            "attempts": self.attempts,
            "max_level_reached": self.max_level_reached,
        }
