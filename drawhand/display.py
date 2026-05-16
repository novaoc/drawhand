"""Terminal output formatting — tables, charts, and visualizations."""

from typing import Optional


def fmt_prob(p: float) -> str:
    """Format a probability as a percentage string."""
    return f"{p * 100:>5.1f}%"


def prob_bar(
    p: float,
    width: int = 20,
    fill: str = "█",
    empty: str = "░",
) -> str:
    """ASCII probability bar.

    Args:
        p: Probability (0.0 to 1.0).
        width: Width of the bar in characters.
        fill: Character for filled portion.
        empty: Character for empty portion.

    Returns:
        String representation.
    """
    filled = int(round(p * width))
    return fill * filled + empty * (width - filled)


def summary_table(
    rows: list[tuple],
    headers: list[str],
    widths: Optional[list[int]] = None,
) -> str:
    """Render a simple table.

    Args:
        rows: List of tuples, each row is data.
        headers: Column headers.
        widths: Column widths (auto-computed if not provided).

    Returns:
        Formatted table string.
    """
    if not rows:
        return "(no data)"

    col_count = len(headers)
    if widths is None:
        widths = [len(h) for h in headers]
        for row in rows:
            for i, val in enumerate(row):
                widths[i] = max(widths[i], len(str(val)))

    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    sep = "  ".join("─" * w for w in widths)

    lines = [fmt.format(*headers), sep]
    for row in rows:
        lines.append(fmt.format(*[str(v) for v in row]))

    return "\n".join(lines)


def opening_hand_summary(
    deck_size: int,
    copies: int,
    card_name: str,
    hand_size: int,
    probs: dict[str, float],
) -> str:
    """Format opening hand probability summary."""
    lines = [
        f"  Deck: {deck_size} cards  |  Hand: {hand_size} cards  |  Copies: {copies}×",
        "",
        f"  Opening hand probabilities for '{card_name}':",
        "",
    ]

    # Distribution
    for k in sorted(probs.keys()):
        if k in ("at_least_1",):
            continue
        p = probs[k]
        bar = prob_bar(p)
        lines.append(f"    Exactly {k}: {fmt_prob(p)}  {bar}")

    lines.append("")
    lines.append(f"  At least 1: {fmt_prob(probs.get('at_least_1', 0))}")

    # Expected value
    ev = hand_size * (copies / deck_size)
    sd = (hand_size * (copies / deck_size) * (1 - copies / deck_size) *
          ((deck_size - hand_size) / (deck_size - 1))) ** 0.5
    lines.append(f"  Expected:   {ev:.2f} cards  (σ ≈ {sd:.2f})")

    return "\n".join(lines)


def turn_by_turn_summary(
    target_card: str,
    results: dict[int, float],
    max_turns: int,
) -> str:
    """Format turn-by-turn probability summary."""
    lines = [
        f"  Cumulative probability of drawing '{target_card}' by each turn:",
        "",
    ]

    for turn in range(1, max_turns + 1):
        p = results.get(turn, 0.0)
        bar = prob_bar(p)
        lines.append(f"    Turn {turn}: {fmt_prob(p)}  {bar}")

    return "\n".join(lines)
