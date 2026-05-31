"""drawhand CLI — card draw probability at your fingertips."""

import argparse
import json
import sys
from typing import Optional

from drawhand import __version__
from drawhand.core import (
    p_exact,
    p_at_least,
    p_at_most,
    opening_hand_probs,
    monte_carlo_hand,
    monte_carlo_by_turn,
    expected_value,
    std_dev,
)
from drawhand.deck import parse_decklist, format_as_table
from drawhand.display import (
    fmt_prob,
    opening_hand_summary,
    turn_by_turn_summary,
    summary_table,
)
from drawhand.games import get_preset, list_presets, PRESETS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="drawhand",
        description="TCG/CCG draw probability calculator. "
                    "Calculate the odds of drawing specific cards from your deck.",
        epilog="Examples:\n"
               "  drawhand odds -d 60 -c 4 -n 7          # Basic hypergeometric\n"
               "  drawhand hand --deck-list deck.txt       # Opening hand analysis from file\n"
               "  drawhand hand -d 60 -c 4                # Quick opening hand calc\n"
               "  drawhand simulate deck.txt -t 10000     # Monte Carlo simulation\n"
               "  drawhand turns deck.txt --max-turns 5    # By-turn probabilities\n"
               "  drawhand games                           # List game presets",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"drawhand v{__version__}",
    )

    sub = parser.add_subparsers(dest="command", help="Available commands")

    # === odds ===
    odds = sub.add_parser("odds", help="Basic hypergeometric probability")
    odds.add_argument("-d", "--deck", type=int, default=60, help="Deck size (default: 60)")
    odds.add_argument("-c", "--copies", type=int, required=True, help="Copies of target card")
    odds.add_argument("-n", "--draws", type=int, default=7, help="Cards drawn (default: 7)")
    odds.add_argument("-k", "--target", type=int, default=1, help="Target count (default: 1)")
    odds.add_argument("--exact", action="store_true", help="Calculate P(exactly k) instead of P(at least k)")
    odds.add_argument("--at-most", action="store_true", help="Calculate P(at most k) instead of P(at least k)")
    odds.add_argument("--json", action="store_true", help="Output as JSON")

    # === hand ===
    hand = sub.add_parser("hand", help="Opening hand probability analysis")
    hand.add_argument("-d", "--deck", type=int, help="Deck size (overrides game preset)")
    hand.add_argument("-c", "--copies", type=int, help="Copies of target card")
    hand.add_argument("-n", "--hand-size", type=int, help="Hand size (overrides game preset)")
    hand.add_argument("-g", "--game", type=str, default="oneshot", help=f"Game preset: {', '.join(PRESETS.keys())}")
    hand.add_argument("--deck-list", type=str, help="Path to decklist file")
    hand.add_argument("--card", type=str, help="Card name to track (when using --deck-list)")
    hand.add_argument("--json", action="store_true", help="Output as JSON")

    # === simulate ===
    sim = sub.add_parser("simulate", help="Monte Carlo opening hand simulation")
    sim.add_argument("decklist", type=str, help="Path to decklist file")
    sim.add_argument("-n", "--hand-size", type=int, default=7, help="Hand size (default: 7)")
    sim.add_argument("-t", "--trials", type=int, default=100_000, help="Simulation trials (default: 100000)")
    sim.add_argument("--card", type=str, help="Specific card to track (omit to track all)")
    sim.add_argument("--json", action="store_true", help="Output as JSON")
    sim.add_argument("--seed", type=int, help="Random seed for reproducibility")

    # === turns ===
    turns = sub.add_parser("turns", help="Turn-by-turn probability")
    turns.add_argument("decklist", type=str, help="Path to decklist file")
    turns.add_argument("--card", type=str, required=True, help="Card name to track")
    turns.add_argument("-n", "--hand-size", type=int, default=7, help="Hand size (default: 7)")
    turns.add_argument("-m", "--max-turns", type=int, default=5, help="Max turns (default: 5)")
    turns.add_argument("-c", "--cards-per-turn", type=int, default=1, help="Cards drawn per turn (default: 1)")
    turns.add_argument("-t", "--trials", type=int, default=50_000, help="Simulation trials (default: 50000)")
    turns.add_argument("--json", action="store_true", help="Output as JSON")
    turns.add_argument("--seed", type=int, help="Random seed for reproducibility")

    # === games ===
    sub.add_parser("games", help="List available game presets")

    return parser


def cmd_odds(args: argparse.Namespace) -> int:
    """Handle the 'odds' subcommand."""
    if args.deck <= 0:
        print("Error: deck size must be positive", file=sys.stderr)
        return 1
    if args.copies < 0:
        print("Error: copies cannot be negative", file=sys.stderr)
        return 1
    if args.draws < 0:
        print("Error: draws cannot be negative", file=sys.stderr)
        return 1
    if args.copies > args.deck:
        print("Error: copies cannot exceed deck size", file=sys.stderr)
        return 1

    if args.exact:
        prob = p_exact(args.deck, args.copies, args.draws, args.target)
    elif args.at_most:
        prob = p_at_most(args.deck, args.copies, args.draws, args.target)
    else:
        prob = p_at_least(args.deck, args.copies, args.draws, args.target)

    ev = expected_value(args.deck, args.copies, args.draws)
    sd = std_dev(args.deck, args.copies, args.draws)

    if args.json:
        data = {
            "deck_size": args.deck,
            "copies": args.copies,
            "draws": args.draws,
            "target": args.target,
            "mode": "exact" if args.exact else ("at_most" if args.at_most else "at_least"),
            "probability": prob,
            "expected_value": ev,
            "std_dev": sd,
        }
        print(json.dumps(data, indent=2))
        return 0

    print(f"  Deck: {args.deck} cards  |  Draw: {args.draws}  |  Target copies: {args.copies}")
    print(f"  Looking for exactly {args.target} copy(ies)")
    print()
    print(f"  P = {fmt_prob(prob)}")
    print(f"  E[X] = {ev:.2f}  (σ = {sd:.2f})")
    print()
    if prob > 0:
        print(f"  1 in {1/prob:.0f} hands")
    return 0


def cmd_hand(args: argparse.Namespace) -> int:
    """Handle the 'hand' subcommand."""
    preset = get_preset(args.game) or PRESETS["oneshot"]
    deck_size = args.deck or preset.default_deck_size
    hand_size = args.hand_size or preset.default_hand_size

    if args.deck_list:
        try:
            with open(args.deck_list) as f:
                card_counts = parse_decklist(f.read())
        except FileNotFoundError:
            print(f"Error: file not found: {args.deck_list}", file=sys.stderr)
            return 1

        if not card_counts:
            print("Error: empty decklist or unable to parse", file=sys.stderr)
            return 1

        total_cards = sum(card_counts.values())
        if total_cards < deck_size:
            print(f"Warning: decklist has {total_cards} cards, expected {deck_size}", file=sys.stderr)
        deck_size = total_cards

        if args.card:
            copies = card_counts.get(args.card, 0)
            card_name = args.card
            if copies == 0:
                print(f"Error: '{args.card}' not found in decklist", file=sys.stderr)
                return 1
        else:
            # Use the card with most copies
            card_name, copies = max(card_counts.items(), key=lambda x: x[1])

        probs = opening_hand_probs(deck_size, copies, hand_size)

        if args.json:
            data = {
                "deck_size": deck_size,
                "hand_size": hand_size,
                "card": card_name,
                "copies": copies,
                "probabilities": {k: round(v, 6) for k, v in probs.items()},
                "expected_value": round(hand_size * (copies / deck_size), 4),
            }
            print(json.dumps(data, indent=2))
            return 0

        print(f"\n  📋 Decklist: {args.deck_list}")
        print(format_as_table(card_counts))
        print()
        print(opening_hand_summary(deck_size, copies, card_name, hand_size, probs))
        return 0

    # Manual mode
    if not args.copies:
        print("Error: --copies is required without --deck-list", file=sys.stderr)
        return 1

    copies = args.copies
    card_name = f"{copies}× card"
    probs = opening_hand_probs(deck_size, copies, hand_size)

    if args.json:
        data = {
            "deck_size": deck_size,
            "hand_size": hand_size,
            "copies": copies,
            "probabilities": {k: round(v, 6) for k, v in probs.items()},
            "expected_value": round(hand_size * (copies / deck_size), 4),
        }
        print(json.dumps(data, indent=2))
        return 0

    print(f"\n  🃏 Opening Hand Analysis ({preset.name})")
    print(opening_hand_summary(deck_size, copies, card_name, hand_size, probs))
    return 0


def cmd_simulate(args: argparse.Namespace) -> int:
    """Handle the 'simulate' subcommand."""
    import random as _random
    if hasattr(args, 'seed') and args.seed is not None:
        _random.seed(args.seed)

    try:
        with open(args.decklist) as f:
            card_counts = parse_decklist(f.read())
    except FileNotFoundError:
        print(f"Error: file not found: {args.decklist}", file=sys.stderr)
        return 1

    if not card_counts:
        print("Error: empty decklist or unable to parse", file=sys.stderr)
        return 1

    total = sum(card_counts.values())
    if args.card and args.card not in card_counts:
        print(f"Error: '{args.card}' not found in decklist", file=sys.stderr)
        return 1

    print(f"  Simulating {args.trials:,} opening hands...", file=sys.stderr)

    results = monte_carlo_hand(
        card_counts,
        hand_size=args.hand_size,
        target_card=args.card,
        decks_only=bool(args.card),
        trials=args.trials,
    )

    if args.json:
        print(json.dumps({
            "trials": args.trials,
            "hand_size": args.hand_size,
            "total_cards": total,
            "results": {k: round(v, 6) for k, v in results.items()
                       if k not in ("hand_size", "trials")},
        }, indent=2))
        return 0

    print(f"\n  🎲 Monte Carlo Results ({args.trials:,} trials)")
    print(f"  Deck: {total} cards  |  Hand: {args.hand_size}")
    print()

    rows = []
    for card, prob in sorted(results.items(), key=lambda x: -x[1]):
        if card in ("hand_size", "trials"):
            continue
        rows.append((card, card_counts.get(card, "?"), fmt_prob(prob)))

    print(summary_table(rows, ["Card", "Copies", "P(at least 1)"]))
    return 0


def cmd_turns(args: argparse.Namespace) -> int:
    """Handle the 'turns' subcommand."""
    import random as _random
    if hasattr(args, 'seed') and args.seed is not None:
        _random.seed(args.seed)

    try:
        with open(args.decklist) as f:
            card_counts = parse_decklist(f.read())
    except FileNotFoundError:
        print(f"Error: file not found: {args.decklist}", file=sys.stderr)
        return 1

    if not card_counts:
        print("Error: empty decklist or unable to parse", file=sys.stderr)
        return 1

    if args.card not in card_counts:
        print(f"Error: '{args.card}' not found in decklist", file=sys.stderr)
        return 1

    copies = card_counts[args.card]
    total = sum(card_counts.values())

    print(f"  Simulating {args.trials:,} games...", file=sys.stderr)

    results = monte_carlo_by_turn(
        card_counts,
        target_card=args.card,
        hand_size=args.hand_size,
        max_turns=args.max_turns,
        cards_per_turn=args.cards_per_turn,
        trials=args.trials,
        _deck_size_override=total,
    )

    if args.json:
        print(json.dumps({
            "card": args.card,
            "copies": copies,
            "deck_size": total,
            "hand_size": args.hand_size,
            "cards_per_turn": args.cards_per_turn,
            "trials": args.trials,
            "probabilities": {str(k): round(v, 6) for k, v in results.items()},
        }, indent=2))
        return 0

    print(f"\n  📈 Turn-by-Turn Analysis")
    print(f"  Deck: {total} cards  |  Tracking: {args.card} ({copies}×)")
    print(f"  Hand: {args.hand_size}  |  Draw: {args.cards_per_turn}/turn  |  Trials: {args.trials:,}")
    print()
    print(turn_by_turn_summary(args.card, results, args.max_turns))
    return 0


def cmd_games(args: argparse.Namespace) -> int:
    """Handle the 'games' subcommand."""
    presets = list_presets()
    print("\n  🎮 Available Game Presets\n")
    rows = []
    for p in presets:
        rows.append((p.name, f"D={p.default_deck_size}", f"H={p.default_hand_size}",
                     p.mulligan_type or "none", p.description))
    print(summary_table(rows, ["Game", "Deck", "Hand", "Mulligan", "Notes"]))
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    command_map = {
        "odds": cmd_odds,
        "hand": cmd_hand,
        "simulate": cmd_simulate,
        "turns": cmd_turns,
        "games": cmd_games,
    }

    if not args.command or args.command not in command_map:
        parser.print_help()
        return 1

    return command_map[args.command](args)


app = main
