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
    monte_carlo_multi,
    monte_carlo_with_mulligans,
    monte_carlo_keep,
    expected_value,
    std_dev,
)
from drawhand.deck import parse_decklist, parse_decklist_sections, format_as_table, MTG_BASIC_LANDS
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
               "  drawhand keep deck.txt -g pokemon       # Keep/mulligan decision analysis\n"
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
    sim.add_argument("--cards", nargs="+", metavar="CARD", help="Track multiple cards — P(any of them)")
    sim.add_argument("--mulligan", action="store_true", help="Simulate Pokemon-style mulligans (no Basic = redraw)")
    sim.add_argument("--basics", nargs="+", metavar="CARD", help="Cards that count as Basic Pokemon (for --mulligan)")
    sim.add_argument("--max-mulligans", type=int, default=3, help="Max mulligan attempts (default: 3)")
    sim.add_argument("-g", "--game", type=str, help=f"Game preset: {', '.join(PRESETS.keys())} (auto-detects basics for Pokemon)")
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
    turns.add_argument("-g", "--game", type=str, help=f"Game preset: {', '.join(PRESETS.keys())} (sets hand size and cards/turn defaults)")
    turns.add_argument("--json", action="store_true", help="Output as JSON")
    turns.add_argument("--seed", type=int, help="Random seed for reproducibility")

    # === keep ===
    keep = sub.add_parser("keep", help="Keep/mulligan decision analysis")
    keep.add_argument("decklist", type=str, help="Path to decklist file")
    keep.add_argument("-g", "--game", type=str, default="pokemon",
                      help=f"Game preset: {', '.join(PRESETS.keys())} (default: pokemon)")
    keep.add_argument("-n", "--hand-size", type=int, help="Hand size (overrides game preset)")
    keep.add_argument("-t", "--trials", type=int, default=100_000, help="Simulation trials (default: 100000)")
    keep.add_argument("--basics", nargs="+", metavar="CARD",
                      help="Cards that count as Basic Pokemon (auto-detected from decklist sections if omitted)")
    keep.add_argument("--lands", nargs="+", metavar="CARD",
                      help="Cards that count as lands for MTG (auto-detects basic lands if omitted)")
    keep.add_argument("--min-lands", type=int, default=2, help="Minimum lands to keep (MTG, default: 2)")
    keep.add_argument("--max-lands", type=int, default=5, help="Maximum lands to keep (MTG, default: 5)")
    keep.add_argument("--json", action="store_true", help="Output as JSON")
    keep.add_argument("--seed", type=int, help="Random seed for reproducibility")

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

    # Validate card names early
    if args.card and args.card not in card_counts:
        print(f"Error: '{args.card}' not found in decklist", file=sys.stderr)
        return 1
    if args.cards:
        for c in args.cards:
            if c not in card_counts:
                print(f"Error: '{c}' not found in decklist", file=sys.stderr)
                return 1

    # === Multi-card OR simulation ===
    if args.cards:
        print(f"  Simulating {args.trials:,} opening hands...", file=sys.stderr)

        results = monte_carlo_multi(
            card_counts,
            target_cards=args.cards,
            hand_size=args.hand_size,
            trials=args.trials,
        )

        if args.json:
            print(json.dumps({
                "mode": "multi",
                "trials": args.trials,
                "hand_size": args.hand_size,
                "total_cards": total,
                "target_cards": args.cards,
                "p_any": round(results["any"], 6),
                "per_card": {c: round(results[c], 6) for c in args.cards},
            }, indent=2))
            return 0

        print(f"\n  🎲 Multi-Card Monte Carlo ({args.trials:,} trials)")
        print(f"  Deck: {total} cards  |  Hand: {args.hand_size}")
        print(f"  Tracking: {' OR '.join(args.cards)}")
        print()

        rows = []
        for card in args.cards:
            rows.append((card, card_counts[card], fmt_prob(results[card])))
        rows.append(("── ANY OF ABOVE ──", "—", fmt_prob(results["any"])))
        print(summary_table(rows, ["Card", "Copies", "P(at least 1)"]))
        return 0

    # === Mulligan simulation ===
    if args.mulligan:
        # Auto-detect basics from decklist sections when --game pokemon
        basics = args.basics
        if not basics and hasattr(args, 'game') and args.game and args.game.lower() == "pokemon":
            sections = parse_decklist_sections(open(args.decklist).read())
            if "pokemon" in sections:
                basics = list(set(sections["pokemon"]))

        if not basics:
            print("Error: --basics is required with --mulligan (or use --game pokemon for auto-detect)", file=sys.stderr)
            print("  Example: --mulligan --basics \"Pidgey\" \"Pidgeotto\" \"Pidgeot ex\"", file=sys.stderr)
            print("  Or:      --mulligan --game pokemon", file=sys.stderr)
            return 1

        for b in basics:
            if b not in card_counts:
                print(f"Error: '{b}' not found in decklist", file=sys.stderr)
                return 1

        print(f"  Simulating {args.trials:,} games with mulligans...", file=sys.stderr)

        results = monte_carlo_with_mulligans(
            card_counts,
            basic_cards=basics,
            target_card=args.card,
            hand_size=args.hand_size,
            max_mulligans=args.max_mulligans,
            trials=args.trials,
        )

        if args.json:
            data = {
                "mode": "mulligan",
                "trials": args.trials,
                "hand_size": args.hand_size,
                "total_cards": total,
                "basics": basics,
                "mulligan_rate": round(results["mulligan_rate"], 6),
                "avg_mulligans": round(results["avg_mulligans"], 4),
            }
            for k, v in results.items():
                if k.startswith("mulligan_") and k != "mulligan_rate" and k != "avg_mulligans":
                    data[k] = round(v, 6)
            if args.card:
                data["target_card"] = args.card
                data["p_target_after_mulligans"] = round(results["target_card"], 6)
            print(json.dumps(data, indent=2))
            return 0

        basic_total = sum(card_counts[b] for b in basics)
        print(f"\n  🔄 Mulligan Simulation ({args.trials:,} trials)")
        print(f"  Deck: {total} cards  |  Hand: {args.hand_size}")
        print(f"  Basic Pokemon: {', '.join(basics)} ({basic_total} total copies)")
        print()

        mull_rate = results["mulligan_rate"]
        print(f"  Mulligan rate: {fmt_prob(mull_rate)}")
        print(f"  Avg mulligans per game: {results['avg_mulligans']:.2f}")
        print()

        # Breakdown
        rows = []
        for k in sorted(results.keys()):
            if k.startswith("mulligan_") and k not in ("mulligan_rate", "avg_mulligans"):
                n = int(k.split("_")[1])
                label = f"{n} mulligans" if n != 0 else "No mulligan"
                rows.append((label, fmt_prob(results[k])))
        print(summary_table(rows, ["Scenario", "Frequency"]))

        if args.card:
            print()
            print(f"  P({args.card}) after mulligans: {fmt_prob(results['target_card'])}")

        return 0

    # === Standard single-card / all-cards simulation ===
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

    # Apply game preset defaults
    preset = get_preset(args.game) if hasattr(args, 'game') and args.game else None
    if preset:
        if args.hand_size == 7:  # Only override if using default
            args.hand_size = preset.default_hand_size
        if args.cards_per_turn == 1 and preset.cards_per_turn != 1:
            args.cards_per_turn = preset.cards_per_turn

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


def cmd_keep(args: argparse.Namespace) -> int:
    """Handle the 'keep' subcommand — keep/mulligan decision analysis."""
    import random as _random
    if hasattr(args, 'seed') and args.seed is not None:
        _random.seed(args.seed)

    game = args.game.lower() if args.game else "pokemon"

    try:
        with open(args.decklist) as f:
            text = f.read()
            card_counts = parse_decklist(text)
    except FileNotFoundError:
        print(f"Error: file not found: {args.decklist}", file=sys.stderr)
        return 1

    if not card_counts:
        print("Error: empty decklist or unable to parse", file=sys.stderr)
        return 1

    total = sum(card_counts.values())
    preset = get_preset(game)
    hand_size = args.hand_size or (preset.default_hand_size if preset else 7)

    keep_cards: list[str] | None = None
    min_keep = 1
    max_keep: int | None = None
    label = ""

    if game == "pokemon":
        basics = args.basics
        if not basics:
            sections = parse_decklist_sections(text)
            if "pokemon" in sections:
                basics = list(set(sections["pokemon"]))
        if not basics:
            print("Error: could not auto-detect Basic Pokemon from decklist.", file=sys.stderr)
            print("  Add section headers like 'Pokemon:' to your decklist,", file=sys.stderr)
            print("  or specify --basics manually.", file=sys.stderr)
            return 1

        for b in basics:
            if b not in card_counts:
                print(f"Error: '{b}' not found in decklist", file=sys.stderr)
                return 1

        keep_cards = basics
        basic_total = sum(card_counts[b] for b in basics)
        label = f"  Keep criteria: at least 1 Basic Pokemon in hand"
        detail = f"  Basic Pokemon: {', '.join(basics)} ({basic_total} total copies)"

    elif game == "mtg":
        lands = args.lands
        if not lands:
            sections = parse_decklist_sections(text)
            if "lands" in sections:
                lands = list(set(sections["lands"]))
            if not lands:
                # Auto-detect basic lands from the full deck
                lands = [name for name in card_counts if name in MTG_BASIC_LANDS]

        if not lands:
            print("Error: could not auto-detect lands from decklist.", file=sys.stderr)
            print("  Add section headers like 'Lands:' to your decklist,", file=sys.stderr)
            print("  or specify --lands manually.", file=sys.stderr)
            return 1

        for land in lands:
            if land not in card_counts:
                print(f"Error: '{land}' not found in decklist", file=sys.stderr)
                return 1

        keep_cards = lands
        min_keep = args.min_lands
        max_keep = args.max_lands
        land_total = sum(card_counts[l] for l in lands)
        label = f"  Keep criteria: {min_keep}-{max_keep} lands in opening hand"
        detail = f"  Lands: {', '.join(lands)} ({land_total} total copies)"

    else:
        print(f"Error: keep analysis not yet supported for '{game}'.", file=sys.stderr)
        print("  Supported games: pokemon, mtg", file=sys.stderr)
        return 1

    print(f"  Simulating {args.trials:,} opening hands...", file=sys.stderr)

    results = monte_carlo_keep(
        card_counts,
        keep_cards=keep_cards,
        hand_size=hand_size,
        trials=args.trials,
        min_keep=min_keep,
        max_keep=max_keep,
    )

    if args.json:
        data = {
            "game": game,
            "trials": args.trials,
            "hand_size": hand_size,
            "total_cards": total,
            "keep_cards": keep_cards,
            "min_keep": min_keep,
            "max_keep": max_keep,
            "keep_rate": round(results["keep_rate"], 6),
            "avg_mulligans": round(results["avg_mulligans"], 4),
        }
        for k, v in results.items():
            if k.startswith("mulligan_") and k not in ("mulligan_rate", "avg_mulligans"):
                data[k] = round(v, 6)
        print(json.dumps(data, indent=2))
        return 0

    game_name = preset.name if preset else game.title()
    print(f"\n  🎯 Keep/Mulligan Analysis ({args.trials:,} trials)")
    print(f"  Game: {game_name}  |  Deck: {total} cards  |  Hand: {hand_size}")
    print(detail)
    print(label)
    print()

    keep_rate = results["keep_rate"]
    print(f"  Keep rate (first draw): {fmt_prob(keep_rate)}")
    print(f"  Avg mulligans per game: {results['avg_mulligans']:.2f}")
    print()

    # Breakdown
    rows = []
    for k in sorted(results.keys()):
        if k.startswith("mulligan_") and k not in ("mulligan_rate", "avg_mulligans"):
            n = int(k.split("_")[1])
            label_str = f"{n} mulligan{'s' if n != 1 else ''}" if n != 0 else "No mulligan (keep)"
            rows.append((label_str, fmt_prob(results[k])))
    print(summary_table(rows, ["Scenario", "Frequency"]))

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
        "keep": cmd_keep,
        "games": cmd_games,
    }

    if not args.command or args.command not in command_map:
        parser.print_help()
        return 1

    return command_map[args.command](args)


app = main
