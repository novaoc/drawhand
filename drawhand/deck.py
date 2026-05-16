"""Decklist parsing — convert text decklists into card count data."""

import re
from typing import Optional


def parse_decklist(text: str) -> dict[str, int]:
    """Parse a plain-text decklist into card_name -> count mapping.

    Supports multiple formats:
    - `4 Card Name` (count + name)
    - `4x Card Name` (count with x suffix)
    - `4 Card Name (SET) 123/162` (with set info — stripped)
    - Lines starting with `#`, `//`, or empty are ignored
    - Lines containing common section headers (Pokémon, Trainers, etc.) are ignored

    Args:
        text: The raw decklist text.

    Returns:
        Dict mapping clean card name to count.
    """
    counts: dict[str, int] = {}
    section_headers = {"pokémon", "pokemon", "trainers", "trainer",
                       "energy", "creatures", "instants", "sorceries",
                       "lands", "artifacts", "enchantments", "planeswalkers",
                       "spells", "main", "sideboard", "extra"}

    for line in text.strip().split("\n"):
        line = line.strip()

        # Skip empty lines, comments, and dividers
        if not line or line.startswith("#") or line.startswith("//"):
            continue

        # Skip section headers
        if re.match(r"^##?\s*", line) or line.lower().rstrip(":") in section_headers:
            continue
        # Skip lines that are just section headers with colon
        if line.lower().rstrip(":") in section_headers or line.lower().startswith(("pok", "train", "energy", "creat", "instant", "sorcery", "land", "artifact", "enchant", "planes", "spell", "side")):
            # Check if it looks like a header (no number at start)
            if not re.match(r"^\d", line):
                continue

        # Parse "4 Card Name" or "4x Card Name" or "4 Card Name (SET) 123/162"
        # Also handle "4 Card Name *" for Pokemon asterisks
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
