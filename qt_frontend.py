import random
import sys
from typing import List

from PyQt5 import QtCore, QtGui, QtWidgets

from majiang_rules import (
    ALL_TILES,
    Meld,
    build_wall,
    evaluate_hand,
    possible_actions_after_discard,
)

# Unicode bases for Mahjong tile block.
UNICODE_BASE = {"C": 0x1F006, "B": 0x1F00F, "D": 0x1F018}


def tile_to_unicode(tile: str) -> str:
    """Convert tile code to its Mahjong Unicode character."""
    suit, rank = tile[0], int(tile[1:])
    base = UNICODE_BASE[suit]
    return chr(base + rank)


def sort_hand(hand: List[str]) -> List[str]:
    """Sort hand by suit then rank."""
    suit_order = {s: i for i, s in enumerate(("B", "C", "D"))}
    return sorted(hand, key=lambda t: (suit_order[t[0]], int(t[1:])))


class TileLabel(QtWidgets.QLabel):
    clicked = QtCore.pyqtSignal(str)

    def __init__(self, tile: str, parent=None):
        super().__init__(parent)
        self.tile = tile
        self.setText(tile_to_unicode(tile))
        self.setAlignment(QtCore.Qt.AlignCenter)
        self.setFixedSize(50, 70)
        font = QtGui.QFont("Arial", 28)
        self.setFont(font)
        self.setFrameStyle(QtWidgets.QFrame.Panel | QtWidgets.QFrame.Raised)
        self.setLineWidth(2)

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() == QtCore.Qt.LeftButton:
            self.clicked.emit(self.tile)
        super().mousePressEvent(event)


class MahjongWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sichuan Mahjong (Unicode)")

        self.wall: List[str] = []
        self.hand: List[str] = []
        self.discards: List[str] = []
        self.open_melds: List[Meld] = []

        self.status_label = QtWidgets.QLabel("点击手牌打出，或抽牌。")
        self.hand_layout = QtWidgets.QHBoxLayout()
        self.discard_label = QtWidgets.QLabel("弃牌：")
        self.log = QtWidgets.QTextEdit()
        self.log.setReadOnly(True)

        main_widget = QtWidgets.QWidget()
        main_layout = QtWidgets.QVBoxLayout()
        main_layout.addWidget(self.status_label)

        hand_frame = QtWidgets.QFrame()
        hand_frame.setFrameStyle(QtWidgets.QFrame.Box | QtWidgets.QFrame.Plain)
        hand_frame.setLayout(self.hand_layout)
        main_layout.addWidget(QtWidgets.QLabel("我的手牌"))
        main_layout.addWidget(hand_frame)

        btn_layout = QtWidgets.QHBoxLayout()
        draw_btn = QtWidgets.QPushButton("抽牌")
        draw_btn.clicked.connect(self.draw_tile)
        win_btn = QtWidgets.QPushButton("检查胡牌")
        win_btn.clicked.connect(self.check_win)
        actions_btn = QtWidgets.QPushButton("查看可响应")
        actions_btn.clicked.connect(self.show_actions)
        reset_btn = QtWidgets.QPushButton("重置")
        reset_btn.clicked.connect(self.reset_game)

        btn_layout.addWidget(draw_btn)
        btn_layout.addWidget(win_btn)
        btn_layout.addWidget(actions_btn)
        btn_layout.addWidget(reset_btn)
        main_layout.addLayout(btn_layout)

        discard_frame = QtWidgets.QFrame()
        discard_layout = QtWidgets.QHBoxLayout()
        discard_layout.addWidget(self.discard_label)
        discard_frame.setLayout(discard_layout)
        main_layout.addWidget(discard_frame)

        main_layout.addWidget(QtWidgets.QLabel("日志"))
        main_layout.addWidget(self.log)

        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)

        self.reset_game()

    def reset_game(self) -> None:
        self.wall = build_wall()
        random.shuffle(self.wall)
        self.hand = [self.wall.pop() for _ in range(13)]
        self.discards = []
        self.open_melds = []
        self.status_label.setText("新一局开始。")
        self.refresh_hand()
        self.update_discards()
        self.log.clear()
        self.log.append("准备开始，手牌 13 张。")

    def refresh_hand(self) -> None:
        # Clear layout items.
        while self.hand_layout.count():
            item = self.hand_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        self.hand = sort_hand(self.hand)
        for tile in self.hand:
            label = TileLabel(tile)
            label.clicked.connect(self.on_tile_clicked)
            self.hand_layout.addWidget(label)
        spacer = QtWidgets.QSpacerItem(20, 20, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum)
        self.hand_layout.addSpacerItem(spacer)

    def draw_tile(self) -> None:
        if not self.wall:
            self.status_label.setText("摸牌失败，牌墙为空。")
            return
        tile = self.wall.pop()
        self.hand.append(tile)
        self.status_label.setText(f"摸到 {tile}。")
        self.log.append(f"摸牌: {tile}")
        self.refresh_hand()

    def on_tile_clicked(self, tile: str) -> None:
        if tile not in self.hand:
            return
        self.hand.remove(tile)
        self.discards.append(tile)
        self.status_label.setText(f"打出 {tile}。")
        self.log.append(f"出牌: {tile}")
        self.refresh_hand()
        self.update_discards()

    def update_discards(self) -> None:
        text = "弃牌：" + " ".join(tile_to_unicode(t) for t in self.discards[-18:])
        self.discard_label.setText(text)

    def check_win(self) -> None:
        result = evaluate_hand(self.hand)
        if result["win"]:
            patterns = ", ".join(result["patterns"]) if result["patterns"] else "基本胡"
            self.status_label.setText(f"可以胡牌：{patterns}")
            self.log.append(f"胡牌: {patterns}")
        else:
            self.status_label.setText("暂未成胡。")
            self.log.append("未胡。")

    def show_actions(self) -> None:
        if not self.discards:
            self.status_label.setText("无最新弃牌。")
            return
        latest = self.discards[-1]
        actions = possible_actions_after_discard(self.hand, latest, is_next_player=True, open_melds=self.open_melds)
        msg = f"对 {latest} 可选动作: "
        msg += f"chi {len(actions['chi'])} / peng {actions['peng']} / gang {actions['gang']} / hu {actions['hu']}"
        self.status_label.setText(msg)
        self.log.append(msg)


def main() -> None:
    app = QtWidgets.QApplication(sys.argv)
    window = MahjongWindow()
    window.resize(800, 600)
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
