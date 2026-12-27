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
        "jokers_per_level": 0,  # wild cards (value 0), at most one per player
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
        
        # Disconnected player tracking
        self.disconnected_players: Set[str] = set()
        self.mistakes_remaining: int = 0

    def _extreme(self, cards: List[int]) -> Optional[int]:
        """The card that must be played next: lowest ascending, highest descending.
        Jokers (0) never count — they are playable any time."""
        real = [c for c in cards if c != 0]
        if not real:
            return None
        return max(real) if self.config.get("direction") == "descending" else min(real)
        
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

        if self.config.get("direction") not in ("ascending", "descending"):
            raise ValueError(f"Invalid direction: {self.config.get('direction')!r}")
        if not isinstance(self.config.get("mistakes_allowed"), int) or self.config["mistakes_allowed"] < 0:
            raise ValueError("mistakes_allowed must be a non-negative integer")
        if not isinstance(self.config.get("jokers_per_level"), int) or not 0 <= self.config["jokers_per_level"] <= len(self.players):
            raise ValueError("jokers_per_level must be between 0 and the player count")
        self.mistakes_remaining = self.config["mistakes_allowed"]

        # Reset state for new game/level
        self.played_cards = []
        self.current_player_index = 0
        self.attempts += 1
        self.game_start_time = datetime.now()
        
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
        
        # Deal wild cards (value 0), at most one per player
        for i in range(self.config.get("jokers_per_level", 0)):
            hand = self.player_hands[self.players[i].id]
            hand.cards.append(0)
            if self.config.get("cards_sorted", True):
                hand.cards.sort(reverse=self.config.get("direction") == "descending")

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
        
        self.level += 1
        self.log_action("advance", "system", {"new_level": self.level})
        
        # Restart game with new level
        return self.start_game(self.config)
    
    def _handle_restart(self) -> Dict[str, Any]:
        """Restart after failure — level depends on failure_mode config"""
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
        
        if card == 0:
            # Joker: playable any time, never fails, never changes next_expected
            hand.cards.remove(0)
            hand.cards_played.append(0)
            self.played_cards.append(0)
            self.log_action("joker", player_id, {"level": self.level})
            total_cards_remaining = sum(h.card_count for h in self.player_hands.values())
            if total_cards_remaining == 0:
                self.status = GameStatus.SUCCESS
                if self.level > self.max_level_reached:
                    self.max_level_reached = self.level
            self.current_player_index = (self.current_player_index + 1) % len(self.players)
            return self.get_public_state()

        min_card = self._extreme(all_remaining_cards)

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

        min_remaining = self._extreme(all_remaining)
        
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
