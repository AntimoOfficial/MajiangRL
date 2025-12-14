"""Quick demo for Sichuan Mahjong rule utilities."""

from majiang_rules import (
    Meld,
    evaluate_hand,
    possible_actions_after_discard,
)


def demo() -> None:
    hand = ["B1", "B2", "B3", "B2", "B3", "B4", "C3", "C4", "C5", "D7", "D8", "D9", "D9", "D9"]
    melds = [Meld(kind="peng", tiles=("C3", "C3", "C3"))]
    print("当前手牌:", hand)
    print("已有副露:", melds)
    print("胡牌判定:", evaluate_hand(hand, melds))

    discarded = "B3"
    actions = possible_actions_after_discard(hand, discarded_tile=discarded, is_next_player=True, open_melds=melds)
    print(f"对 {discarded} 的可选动作:", actions)


if __name__ == "__main__":
    demo()
