"""
The common frame of the analysis windows: size that fits the screen, a bar with the instruction
and progress, yellow warning bars on top, the measurement selector on the left and one row of
buttons at the bottom (the main action highlighted, "Zamknij" on the right).
"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QSplitter, QVBoxLayout

from gui import theme

MAX_WIDTH, MAX_HEIGHT = 1400, 860          # fits a MacBook Air with the menu bar and the Dock
PRIMARY_STYLE = theme.PRIMARY_BUTTON      # colours from the theme (gui/theme.py)


def fit_to_screen(widget, width: int, height: int, margin: int = 40):
    """Resize to (width, height), but never larger than MAX_* or the free part of the screen."""
    screen = widget.screen() if hasattr(widget, 'screen') and widget.screen() else QApplication.primaryScreen()
    if screen is not None:
        available = screen.availableGeometry()
        width = min(width, available.width() - margin)
        height = min(height, available.height() - margin)
    widget.resize(min(width, MAX_WIDTH), min(height, MAX_HEIGHT))


class InfoBar(QLabel):
    """Light-blue bar: what to do now and how far the queue is."""

    def __init__(self, text: str = '', parent=None):
        super().__init__(text, parent)
        self.setWordWrap(True)
        theme.style(self, theme.INFO_BAR)


def make_primary(button: QPushButton) -> QPushButton:
    return theme.style(button, PRIMARY_STYLE)


class ButtonRow(QHBoxLayout):
    """
    One row of buttons at the bottom of a window: the main action(s) first and highlighted,
    then the others, and "Zamknij" on the right. No button reacts to Enter, because Enter has
    its own meaning in the analysis queues (accept the selection).
    """

    def __init__(self, dialog, primary=(), secondary=(), close=True):
        super().__init__()
        for button in primary:
            make_primary(button)
        for button in list(primary) + list(secondary):
            button.setAutoDefault(False)
            button.setDefault(False)
            self.addWidget(button)
        self.addStretch()
        self.close_button = None
        if close:
            self.close_button = QPushButton('Zamknij')
            self.close_button.setAutoDefault(False)
            self.close_button.clicked.connect(dialog.reject)
            self.addWidget(self.close_button)


def plain(button: QPushButton) -> QPushButton:
    """Default look (the windows used several background colours; only the main action has one now)."""
    return theme.style(button, '')


def analysis_layout(dialog, selector, content, top=(), buttons: ButtonRow = None, selector_width: int = 260):
    """
    Put the parts of an analysis window together:
        warnings / info bars (top)
        selector | content            (in a splitter, the content gets the extra space)
        buttons
    """
    outer = QVBoxLayout(dialog)
    for widget in top:
        outer.addWidget(widget)
    splitter = QSplitter(Qt.Orientation.Horizontal)
    splitter.addWidget(selector)
    splitter.addWidget(content)
    splitter.setStretchFactor(0, 0)
    splitter.setStretchFactor(1, 1)
    splitter.setCollapsible(1, False)
    splitter.setSizes([selector_width, max(dialog.width() - selector_width, 300)])
    outer.addWidget(splitter, 1)
    if buttons is not None:
        outer.addLayout(buttons)
    dialog.splitter = splitter
    return outer
