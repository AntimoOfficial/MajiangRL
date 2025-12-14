"""
Lightweight Sichuan Mahjong rule helper.

Tiles are encoded as two-character strings:
- Suit prefixes: B = bamboo, C = characters (wan), D = dots (tong)
- Ranks: 1-9
Example: "B1" = 1 bamboo, "D9" = 9 dots.

This module focuses on fast rule checks that are convenient for RL agents:
- Deck construction
- Action availability (chi, peng, gang)
- Win detection (standard hand and seven pairs)
- Compact observation utilities (27-dim counts)
The implementation intentionally omits flowers and honors to match Sichuan rules.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

SUITS = ("B", "C", "D")  # Bamboo, Characters, Dots
RANKS = tuple(range(1, 10))
ALL_TILES: Tuple[str, ...] = tuple(f"{suit}{rank}" for suit in SUITS for rank in RANKS)


@dataclass(frozen=True)
class Meld:
    """Represents an exposed or concealed meld."""

    kind: str  # "chi", "peng", "gang"
    tiles: Tuple[str, ...]
    concealed: bool = False


def build_wall() -> List[str]:
    """Return a fresh wall with 4 copies of each suited tile (108 tiles)."""
    wall: List[str] = []
    for tile in ALL_TILES:
        wall.extend([tile] * 4)
    return wall


def tile_to_index(tile: str) -> int:
    """Map tile code to a stable 0-26 index useful for RL observations."""
    suit = tile[0]
    rank = int(tile[1:])
    return SUITS.index(suit) * 9 + (rank - 1)


def hand_to_vector(hand: Sequence[str]) -> List[int]:
    """Convert a hand to a length-27 vector of tile counts."""
    vec = [0] * 27
    for tile in hand:
        vec[tile_to_index(tile)] += 1
    return vec


def _can_form_standard_melds(counts: Counter) -> bool:
    """Recursive check for 4 melds after the pair has been removed."""
    if not counts:
        return True

    tile = sorted(counts.keys())[0]
    qty = counts[tile]
    if qty == 0:
        counts.pop(tile, None)
        return _can_form_standard_melds(counts)

    suit, rank = tile[0], int(tile[1:])

    # Try triplet.
    if qty >= 3:
        counts[tile] -= 3
        if counts[tile] == 0:
            counts.pop(tile)
        if _can_form_standard_melds(counts):
            return True
        counts[tile] = counts.get(tile, 0) + 3  # backtrack

    # Try sequence (only for suited tiles, ranks 1-7).
    if suit in SUITS and rank <= 7:
        needed = [f"{suit}{rank + i}" for i in (1, 2)]
        if all(counts.get(n, 0) > 0 for n in needed):
            counts[tile] -= 1
            counts[needed[0]] -= 1
            counts[needed[1]] -= 1
            for n in (tile, *needed):
                if counts.get(n, 0) == 0:
                    counts.pop(n, None)
            if _can_form_standard_melds(counts):
                return True
            # backtrack
            counts[tile] = counts.get(tile, 0) + 1
            counts[needed[0]] = counts.get(needed[0], 0) + 1
            counts[needed[1]] = counts.get(needed[1], 0) + 1

    return False


def is_seven_pairs(hand: Sequence[str]) -> bool:
    """Seven-pairs win: 14 tiles composed of 7 distinct pairs."""
    if len(hand) != 14:
        return False
    counts = Counter(hand)
    return all(v == 2 for v in counts.values()) and len(counts) == 7


def is_standard_win(hand: Sequence[str], melds: Sequence[Meld] | None = None) -> bool:
    """Check standard win: 4 melds + 1 pair."""
    meld_tile_count = sum(len(m.tiles) for m in melds or [])
    if (len(hand) + meld_tile_count) % 3 != 2:
        return False

    counts = Counter(hand)
    # Remove tiles already in melds from the count space.
    for meld in melds or []:
        for tile in meld.tiles:
            counts[tile] -= 1
            if counts[tile] <= 0:
                counts.pop(tile, None)

    for tile, qty in list(counts.items()):
        if qty >= 2:
            counts[tile] -= 2
            if counts[tile] == 0:
                counts.pop(tile)
            if _can_form_standard_melds(counts.copy()):
                return True
            counts[tile] = counts.get(tile, 0) + 2  # backtrack
    return False


def is_win(hand: Sequence[str], melds: Sequence[Meld] | None = None) -> bool:
    """Composite win check (standard or seven pairs)."""
    return is_seven_pairs(hand) or is_standard_win(hand, melds)


def chi_options(hand: Sequence[str], tile: str, is_next_player: bool) -> List[Tuple[str, str, str]]:
    """
    Return possible chi sequences using a just-discarded tile.

    Only the next player in turn order may chi.
    Returns list of sequences sorted ascending, e.g. ("B2","B3","B4").
    """
    if not is_next_player:
        return []
    suit, rank = tile[0], int(tile[1:])
    if suit not in SUITS:
        return []

    options = []
    for delta in (-2, -1, 0):
        seq = [rank + delta + i for i in range(3)]
        if min(seq) < 1 or max(seq) > 9:
            continue
        candidate = [f"{suit}{r}" for r in seq]
        if tile not in candidate:
            continue
        needed = [t for t in candidate if t != tile]
        if all(hand.count(n) > 0 for n in needed):
            options.append(tuple(candidate))
    return options


def can_peng(hand: Sequence[str], tile: str) -> bool:
    """Peng if you hold two copies of the discarded tile."""
    return hand.count(tile) >= 2


def gang_options(
    hand: Sequence[str],
    tile_from_discard: Optional[str] = None,
    open_melds: Sequence[Meld] | None = None,
) -> Dict[str, List[Tuple[str, ...]]]:
    """
    Compute available gang actions.

    Returns a dict with keys:
    - "an_gang": concealed kongs from 4 in hand
    - "ming_gang": from 3 in hand + discard
    - "bu_gang": upgrade an existing peng meld with the 4th tile
    """
    options: Dict[str, List[Tuple[str, ...]]] = {"an_gang": [], "ming_gang": [], "bu_gang": []}
    counts = Counter(hand)

    for tile, qty in counts.items():
        if qty == 4:
            options["an_gang"].append(tuple([tile] * 4))

    if tile_from_discard:
        if counts[tile_from_discard] >= 3:
            options["ming_gang"].append(tuple([tile_from_discard] * 4))

    peng_tiles = {tuple(m.tiles)[0] for m in open_melds or [] if m.kind == "peng"}
    for tile in peng_tiles:
        if counts[tile] >= 1:
            options["bu_gang"].append(tuple([tile] * 4))

    return options


def all_simples(hand: Sequence[str], melds: Sequence[Meld] | None = None) -> bool:
    """Check if the hand contains no terminals (1 or 9)."""
    for tile in list(hand) + [t for m in melds or [] for t in m.tiles]:
        if tile[1:] in {"1", "9"}:
            return False
    return True


def single_suit(hand: Sequence[str], melds: Sequence[Meld] | None = None) -> bool:
    """Check if all tiles belong to the same suit."""
    suits = {tile[0] for tile in list(hand) + [t for m in melds or [] for t in m.tiles]}
    return len(suits) == 1


def evaluate_hand(hand: Sequence[str], melds: Sequence[Meld] | None = None) -> Dict[str, object]:
    """
    Basic pattern evaluation for Sichuan scoring reference.

    Returns:
    {
        "win": bool,
        "patterns": [<labels>],
    }
    Patterns implemented:
    - "qi_dui": seven pairs
    - "qing_yi_se": single suit
    - "dui_dui_hu": all triplets (including existing peng/gang melds)
    - "quan_duan": all simples (no 1/9)
    """
    result = {"win": False, "patterns": []}
    if is_win(hand, melds):
        result["win"] = True
    else:
        return result

    counts = Counter(hand)
    # Add meld tiles back to counts to make pattern detection simpler.
    for meld in melds or []:
        counts.update(meld.tiles)

    if is_seven_pairs(hand):
        result["patterns"].append("qi_dui")

    if single_suit(hand, melds):
        result["patterns"].append("qing_yi_se")

    triplet_only = True
    temp_counts = counts.copy()
    for tile, qty in list(temp_counts.items()):
        while qty >= 3:
            qty -= 3
        if qty > 0:
            triplet_only = False
            break
    if triplet_only and not is_seven_pairs(hand):
        result["patterns"].append("dui_dui_hu")

    if all_simples(hand, melds):
        result["patterns"].append("quan_duan")

    return result


def possible_actions_after_discard(
    hand: Sequence[str],
    discarded_tile: str,
    is_next_player: bool,
    open_melds: Sequence[Meld] | None = None,
) -> Dict[str, object]:
    """
    Convenience wrapper to enumerate reactions to a discard.

    Returns:
    {
        "chi": list of sequences,
        "peng": bool,
        "gang": {"ming_gang": [...], "bu_gang": [...]},
        "hu": bool,
    }
    """
    actions: Dict[str, object] = {}
    actions["chi"] = chi_options(hand, discarded_tile, is_next_player)
    actions["peng"] = can_peng(hand, discarded_tile)
    gang_ops = gang_options(hand, tile_from_discard=discarded_tile, open_melds=open_melds)
    actions["gang"] = {"ming_gang": gang_ops["ming_gang"], "bu_gang": gang_ops["bu_gang"]}
    actions["hu"] = is_win(list(hand) + [discarded_tile], open_melds)
    return actions


__all__ = [
    "ALL_TILES",
    "Meld",
    "build_wall",
    "tile_to_index",
    "hand_to_vector",
    "is_win",
    "is_standard_win",
    "is_seven_pairs",
    "chi_options",
    "can_peng",
    "gang_options",
    "all_simples",
    "single_suit",
    "evaluate_hand",
    "possible_actions_after_discard",
]
