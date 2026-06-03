"""
drawhand — TCG/CCG draw probability calculator.

Calculate the odds of drawing specific cards from your deck,
with support for hypergeometric analysis and Monte Carlo simulation.
"""

__version__ = "0.3.0"

# Re-export core API
from drawhand.core import (
    p_exact,
    p_at_least,
    p_at_most,
    opening_hand_probs,
    Deck,
    monte_carlo_hand,
    monte_carlo_by_turn,
    monte_carlo_multi,
    monte_carlo_with_mulligans,
    monte_carlo_keep,
    expected_value,
    std_dev,
)
from drawhand.deck import parse_decklist, parse_decklist_sections, format_as_table
from drawhand.games import GamePreset, get_preset, list_presets

__all__ = [
    "p_exact",
    "p_at_least",
    "p_at_most",
    "opening_hand_probs",
    "Deck",
    "monte_carlo_hand",
    "monte_carlo_by_turn",
    "monte_carlo_multi",
    "monte_carlo_with_mulligans",
    "monte_carlo_keep",
    "expected_value",
    "std_dev",
    "parse_decklist",
    "parse_decklist_sections",
    "format_as_table",
    "GamePreset",
    "get_preset",
    "list_presets",
    "__version__",
]
