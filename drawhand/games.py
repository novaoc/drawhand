"""Game-specific presets and defaults."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class GamePreset:
    """Configuration preset for a TCG/CCG game."""

    name: str
    default_deck_size: int
    default_hand_size: int
    cards_per_turn: int
    mulligan_type: Optional[str]  # "london", "mulligan_to", or None
    description: str


PRESETS: dict[str, GamePreset] = {
    "mtg": GamePreset(
        name="Magic: The Gathering",
        default_deck_size=60,
        default_hand_size=7,
        cards_per_turn=1,
        mulligan_type="london",
        description="60-card minimum. 7-card opening hand. 1 card per turn."
    ),
    "pokemon": GamePreset(
        name="Pokémon TCG",
        default_deck_size=60,
        default_hand_size=7,
        cards_per_turn=1,
        mulligan_type="mulligan_to",
        description="60-card deck. 7-card opening hand. Mulligan if no Basic Pokémon."
    ),
    "yugioh": GamePreset(
        name="Yu-Gi-Oh!",
        default_deck_size=40,
        default_hand_size=5,
        cards_per_turn=1,
        mulligan_type=None,
        description="40-card minimum Main Deck. 5-card opening hand. No mulligan."
    ),
    "hearthstone": GamePreset(
        name="Hearthstone",
        default_deck_size=30,
        default_hand_size=3,
        cards_per_turn=1,
        mulligan_type="hearthstone",
        description="30-card deck. 3-card opening hand (going first). 1 card per turn."
    ),
    "lor": GamePreset(
        name="Legends of Runeterra",
        default_deck_size=40,
        default_hand_size=4,
        cards_per_turn=1,
        mulligan_type=None,
        description="40-card deck. 4-card opening hand. 1 card per turn."
    ),
    "oneshot": GamePreset(
        name="One Shot (Custom)",
        default_deck_size=60,
        default_hand_size=7,
        cards_per_turn=1,
        mulligan_type=None,
        description="Custom 60-card. Customizable via flags. No preset rules enforced."
    ),
}


def get_preset(name: str) -> Optional[GamePreset]:
    """Get a game preset by name (case-insensitive)."""
    return PRESETS.get(name.lower())


def list_presets() -> list[GamePreset]:
    """Return all available presets."""
    return list(PRESETS.values())
