"""Decklist parsing — convert text decklists into card count data."""

from __future__ import annotations

import re
from typing import Optional


SECTION_HEADERS = {
    "pokémon", "pokemon", "trainers", "trainer",
    "energy", "creatures", "instants", "sorceries",
    "lands", "artifacts", "enchantments", "planeswalkers",
    "spells", "main", "sideboard", "extra",
}

# Map section names to semantic categories
_SECTION_CATEGORIES: dict[str, str] = {
    "pokémon": "pokemon", "pokemon": "pokemon",
    "trainers": "trainers", "trainer": "trainers",
    "energy": "energy",
    "creatures": "creatures", "instants": "instants",
    "sorceries": "sorceries", "lands": "lands",
    "artifacts": "artifacts", "enchantments": "enchantments",
    "planeswalkers": "planeswalkers", "spells": "spells",
    "main": "main", "sideboard": "sideboard", "extra": "extra",
}

# MTG basic land names
MTG_BASIC_LANDS = {"Plains", "Island", "Swamp", "Mountain", "Forest",
                    "Wastes", "Snow-Covered Plains", "Snow-Covered Island",
                    "Snow-Covered Swamp", "Snow-Covered Mountain",
                    "Snow-Covered Forest"}


def _classify_section(header: str) -> str | None:
    """Classify a section header line into a category name."""
    clean = header.strip().lower().rstrip(":").lstrip("#").strip()
    clean = re.sub(r"\s*\(\d+\)\s*$", "", clean)  # Strip "(14)" counts
    return _SECTION_CATEGORIES.get(clean)


def _is_section_header(line: str) -> bool:
    """Check if a line is a section header (not a card entry).

    Uses strict matching to avoid filtering card names that happen
    to start with section keywords (e.g., 'Energy Retrieval').
    """
    stripped = line.strip()
    low = stripped.lower()

    # Markdown headers: # Pokémon, ## Lands
    if re.match(r"^#{1,4}\s+\S", stripped):
        return True

    # Exact match: "Pokemon" or "Pokemon:"
    if low.rstrip(":") in SECTION_HEADERS:
        return True

    # Exact match with count: "Pokemon (14):" — header word + optional (N) + optional colon
    if re.match(r"^[A-Za-z]+\s*(?:\(\d+\))?\s*:?\s*$", stripped):
        base = re.sub(r"\s*\(\d+\)\s*:?\s*$", "", low).strip()
        if base in SECTION_HEADERS:
            return True

    return False


def parse_decklist(text: str) -> dict[str, int]:
    """Parse a plain-text decklist into card_name -> count mapping.

    Supports multiple formats:
    - `4 Card Name` (count + name)
    - `4x Card Name` (count with x suffix)
    - `4 Card Name (SET) 123/162` (with set info — stripped)
    - Lines starting with `#`, `//`, or empty are ignored
    - Section headers (Pokémon, Trainers, etc.) are ignored

    Args:
        text: The raw decklist text.

    Returns:
        Dict mapping clean card name to count.
    """
    counts: dict[str, int] = {}

    for line in text.strip().split("\n"):
        line = line.strip()

        # Skip empty lines, comments, and dividers
        if not line or line.startswith("#") or line.startswith("//"):
            continue

        # Skip section headers (strict matching)
        if _is_section_header(line):
            continue

        # Parse "4 Card Name" or "4x Card Name" or "4 Card Name (SET) 123/162"
        match = re.match(
            r"(\d+)\s*x?\s*(.+?)(?:\s+\([^)]*\))?(?:\s+\d+/\d+)?(?:\s+\*)?\s*$",
            line,
        )
        if not match:
            # Try simpler format: just "count name"
            match = re.match(r"(\d+)\s+(.+)", line)
            if not match:
                continue

        count = int(match.group(1))
        name = match.group(2).strip()

        # Remove trailing parenthetical set info
        name = re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()
        # Remove trailing collector number
        name = re.sub(r"\s+\d+/\d+\s*$", "", name).strip()
        # Remove trailing asterisks
        name = re.sub(r"\s*\*+\s*$", "", name).strip()

        if name:
            counts[name] = counts.get(name, 0) + count

    return counts


def parse_decklist_sections(text: str) -> dict[str, list[str]]:
    """Parse a decklist and categorize cards by section header.

    Returns a dict mapping category names (e.g., 'pokemon', 'trainers',
    'energy', 'lands') to lists of card names found in that section.

    Cards not under any section header are placed in '_ungrouped'.
    """
    sections: dict[str, list[str]] = {}
    current_category = "_ungrouped"

    for line in text.strip().split("\n"):
        line = line.strip()

        if not line or line.startswith("#") or line.startswith("//"):
            continue

        # Check if this is a section header
        if _is_section_header(line):
            cat = _classify_section(line)
            if cat:
                current_category = cat
                if current_category not in sections:
                    sections[current_category] = []
            continue

        # Parse card line
        match = re.match(
            r"(\d+)\s*x?\s*(.+?)(?:\s+\([^)]*\))?(?:\s+\d+/\d+)?(?:\s+\*)?\s*$",
            line,
        )
        if not match:
            match = re.match(r"(\d+)\s+(.+)", line)
            if not match:
                continue

        count = int(match.group(1))
        name = match.group(2).strip()
        name = re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()
        name = re.sub(r"\s+\d+/\d+\s*$", "", name).strip()
        name = re.sub(r"\s*\*+\s*$", "", name).strip()

        if name:
            if current_category not in sections:
                sections[current_category] = []
            sections[current_category].extend([name] * count)

    return sections


def format_as_table(
    card_counts: dict[str, int],
    max_rows: Optional[int] = None,
) -> str:
    """Format a decklist as a table string.

    Args:
        card_counts: card_name -> count mapping.
        max_rows: If set, only shows top N cards.

    Returns:
        Formatted string.
    """
    sorted_cards = sorted(card_counts.items(), key=lambda x: -x[1])
    if max_rows:
        sorted_cards = sorted_cards[:max_rows]

    total = sum(card_counts.values())
    lines = []
    for name, count in sorted_cards:
        pct = count / total * 100 if total > 0 else 0
        # Visual bar
        bar_len = max(1, int(count / max(card_counts.values()) * 20))
        bar = "█" * bar_len
        lines.append(f"  {count:>3}x {name:<40} {bar}")

    lines.append(f"\n  Total: {total} cards")
    return "\n".join(lines)
