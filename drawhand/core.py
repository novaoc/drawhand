"""Probability engine — hypergeometric distribution and Monte Carlo simulation."""

import math
import random
from collections import Counter
from typing import Optional


def _hypergeometric_exact(
    population: int,
    successes: int,
    draws: int,
    target: int,
) -> float:
    """Probability of drawing exactly `target` successes in `draws` without replacement.

    Uses the hypergeometric PMF: C(k, x) * C(N-k, n-x) / C(N, n)
    where N=population, k=successes, n=draws, x=target.
    """
    if target > successes or target > draws:
        return 0.0
    if draws - target > population - successes:
        return 0.0
    return (
        math.comb(successes, target)
        * math.comb(population - successes, draws - target)
        / math.comb(population, draws)
    )


def p_exact(
    deck_size: int,
    copies: int,
    draws: int,
    target: int,
) -> float:
    """Probability of drawing exactly `target` copies of a card.

    Args:
        deck_size: Total cards in the deck.
        copies: How many copies of the target card are in the deck.
        draws: How many cards are drawn.
        target: How many copies we want to draw (exactly).

    Returns:
        Probability as a float in [0, 1].
    """
    return _hypergeometric_exact(deck_size, copies, draws, target)


def p_at_least(
    deck_size: int,
    copies: int,
    draws: int,
    target: int,
) -> float:
    """Probability of drawing at least `target` copies of a card."""
    if target <= 0:
        return 1.0
    return sum(
        _hypergeometric_exact(deck_size, copies, draws, k)
        for k in range(target, min(copies, draws) + 1)
    )


def p_at_most(
    deck_size: int,
    copies: int,
    draws: int,
    target: int,
) -> float:
    """Probability of drawing at most `target` copies of a card."""
    return sum(
        _hypergeometric_exact(deck_size, copies, draws, k)
        for k in range(0, min(target, copies, draws) + 1)
    )


def opening_hand_probs(
    deck_size: int,
    copies: int,
    hand_size: int = 7,
) -> dict[str, float]:
    """Probability distribution for opening hand.

    Returns dict mapping copy count (as str) to probability.
    Also includes 'at_least_1' and 'mulligan' (0 copies) keys.
    """
    probs: dict[str, float] = {}
    for k in range(0, min(copies, hand_size) + 1):
        probs[str(k)] = _hypergeometric_exact(deck_size, copies, hand_size, k)

    probs["at_least_1"] = p_at_least(deck_size, copies, hand_size, 1)
    return probs


class Deck:
    """Represents a deck of cards for Monte Carlo simulation."""

    def __init__(self, card_counts: dict[str, int]):
        """Initialize deck from card_name -> count mapping.

        Args:
            card_counts: Mapping of card name to number of copies in the deck.
        """
        self._cards: list[str] = []
        for card, count in card_counts.items():
            self._cards.extend([card] * count)
        self._size = len(self._cards)
        random.shuffle(self._cards)
        self._cursor = 0

    @property
    def size(self) -> int:
        return self._size

    def shuffle(self) -> None:
        """Shuffle the deck and reset the draw cursor."""
        random.shuffle(self._cards)
        self._cursor = 0

    def draw(self, n: int = 1) -> list[str]:
        """Draw n cards from the top of the deck.

        Automatically resets (shuffles) if not enough cards remain.
        """
        if self._cursor + n > self._size:
            self.shuffle()
        hand = self._cards[self._cursor : self._cursor + n]
        self._cursor += n
        return hand

    def reset(self) -> None:
        """Shuffle and reset."""
        self.shuffle()


def monte_carlo_hand(
    card_counts: dict[str, int],
    hand_size: int = 7,
    target_card: str | None = None,
    decks_only: bool = False,
    trials: int = 100_000,
) -> dict[str, float]:
    """Monte Carlo simulation of opening hands.

    Args:
        card_counts: Deck composition (card_name -> count).
        hand_size: Number of cards drawn.
        target_card: Optional specific card to track. If None, tracks all cards.
        decks_only: If True, returns only 'at_least_1' probs per card.
        trials: Number of simulations to run.

    Returns:
        dict mapping card_name (or "at_least_1" for target_card) to probability,
        plus "hand_size" and "trials" metadata.
    """
    deck = Deck(card_counts)
    target_hits = Counter()
    cards_to_track = list(card_counts.keys()) if target_card is None else [target_card]

    for _ in range(trials):
        deck.shuffle()
        hand = deck.draw(hand_size)
        hand_set = set(hand)
        for card in cards_to_track:
            if card in hand_set:
                target_hits[card] += 1

    results: dict[str, float] = {
        card: target_hits[card] / trials for card in cards_to_track
    }
    results["hand_size"] = float(hand_size)
    results["trials"] = float(trials)
    return results


def monte_carlo_by_turn(
    card_counts: dict[str, int],
    target_card: str,
    hand_size: int = 7,
    max_turns: int = 5,
    cards_per_turn: int = 1,
    trials: int = 50_000,
    _deck_size_override: int | None = None,
) -> dict[int, float]:
    """Probability of having drawn at least one copy of target_card by each turn.

    Args:
        card_counts: Deck composition.
        target_card: Card to track.
        hand_size: Initial hand size.
        max_turns: Max turns to simulate.
        cards_per_turn: Cards drawn per turn (default 1).
        trials: Number of simulations.

    Returns:
        dict mapping turn_number -> probability.
    """
    deck = Deck(card_counts)
    deck_size = _deck_size_override or deck.size
    total_draws_needed = hand_size + max_turns * cards_per_turn
    if total_draws_needed > deck_size:
        import warnings
        warnings.warn(
            f"Drawing {total_draws_needed} cards from a {deck_size}-card deck. "
            f"Deck will reshuffle mid-simulation — results beyond turn "
            f"{(deck_size - hand_size) // cards_per_turn} are unreliable.",
            stacklevel=2,
        )

    results: dict[int, float] = {}
    hits: dict[int, int] = {t: 0 for t in range(1, max_turns + 1)}

    for _ in range(trials):
        deck.shuffle()
        hand = deck.draw(hand_size)
        found = target_card in hand

        for turn in range(1, max_turns + 1):
            if found:
                hits[turn] += 1
            else:
                # Draw cards for this turn
                drawn = deck.draw(cards_per_turn)
                if target_card in drawn:
                    found = True
                    hits[turn] += 1

    return {t: hits[t] / trials for t in range(1, max_turns + 1)}


def expected_value(
    deck_size: int,
    copies: int,
    draws: int,
) -> float:
    """Expected number of copies drawn."""
    return draws * (copies / deck_size)


def variance(
    deck_size: int,
    copies: int,
    draws: int,
) -> float:
    """Variance of the hypergeometric distribution."""
    p = copies / deck_size
    n = draws
    N = deck_size
    return n * p * (1 - p) * ((N - n) / (N - 1))


def std_dev(
    deck_size: int,
    copies: int,
    draws: int,
) -> float:
    """Standard deviation."""
    return math.sqrt(variance(deck_size, copies, draws))
