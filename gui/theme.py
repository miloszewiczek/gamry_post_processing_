"""
The theme of the program: light, dark or the same as the system (Widok → Motyw). One place for the
look of the windows: the colours (window, lists, bars, buttons, samples), the style sheet (rounded
fields and buttons, slim scroll bars, tabs underlined in the accent colour) and the icons (one set
of line icons, drawn in the colour of the theme). The colours of the curves and of the data are not
part of the theme; plots are saved in the light colours; nothing here changes a calculation or an
export.

    theme.apply_theme(app)            at start and after set_mode(); also follows the system
    theme.style(widget, template)     a style sheet with {names} from COLORS, kept up to date
    theme.color('status_ok')          one colour (QColor) of the current theme
    theme.track_item_colors(model)    item colours set from the theme follow a change of the theme
    theme.on_change(callback)         callback(dark: bool) after every change
    theme.follow_plot(canvas)         a plot on the screen in the colours of the theme
    with theme.light_plot(figure):    ... saved in the colours of today, whatever the theme
    theme.icon(':file-load.png')      the line icon (gui/resources/icons) for a resource name

On macOS the native controls (buttons, lists, file dialogs) are switched as well, through the
Cocoa API called with ctypes (no extra package). Elsewhere the theme sets only the colours here.
"""
import atexit
import ctypes
import ctypes.util
import shutil
import sys
import tempfile
import weakref
from contextlib import contextmanager
from pathlib import Path

from PyQt5.QtCore import QByteArray, QObject, QPoint, QRect, QRectF, QSettings, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QIcon, QIconEngine, QPainter, QPalette, QPixmap
from PyQt5.QtWidgets import QApplication, QProxyStyle, QStyle, QStyleFactory

SETTINGS_KEY = 'wyglad/motyw'
MODES = {'jasny': 'Jasny', 'ciemny': 'Ciemny', 'system': 'Zgodny z systemem'}
DEFAULT_MODE = 'system'

COLORS = {
    'jasny': dict(
        window='#F5F6F8', surface='#FFFFFF', surface_alt='#EEF0F3', border='#D5D9E0',   # the windows
        control_border='#9AA3AE',                                             # check boxes, radio buttons
        text='#1F2328', muted='#5B6470',                                      # texts and hints
        accent='#2563EB', accent_hover='#1D4ED8', accent_text='white',        # the main action of a window
        selection_bg='#DCE8FF', selection_text='#1F2328',                     # selected rows
        info_bg='#e8f0fe', info_text='#1e3a8a', info_border='#bfd3f6',        # light-blue bar
        warn_bg='#fff3b0', warn_text='#4a3b00', warn_border='#e0c200',        # yellow bar
        status_ok='#15803D', status_partial='#B45309', status_bad='#B91C1C',  # samples: processed or not
        batch_bg='#DCFCE7',                                                   # a sample after "process all"
        row_done_bg='#D4EDDA', row_done_text='#155724', row_sample_bg='#E2E3E5',   # analysed in a window
        # plots: the colours matplotlib draws with (see follow_plot); the files always get these
        plot_bg='white', plot_text='black', plot_axis='black', plot_legend_edge='0.8', plot_blue='blue',
    ),
    'ciemny': dict(
        window='#1E1F22', surface='#26282C', surface_alt='#2F3237', border='#3D4148',
        control_border='#8B939E',
        text='#E6E8EB', muted='#9AA3AE',
        accent='#3B82F6', accent_hover='#60A5FA', accent_text='white',
        selection_bg='#1E3A6B', selection_text='#FFFFFF',
        info_bg='#1E2A44', info_text='#C7D8F8', info_border='#2F4A7A',
        warn_bg='#3A3212', warn_text='#F5E08A', warn_border='#6B5A1A',
        status_ok='#4ADE80', status_partial='#FBBF24', status_bad='#F87171',
        batch_bg='#14532D',
        row_done_bg='#1F3A2A', row_done_text='#86EFAC', row_sample_bg='#3A3D42',
        plot_bg='#26282C', plot_text='#E6E8EB', plot_axis='#AEB4BD', plot_legend_edge='#4B5058', plot_blue='#60A5FA',
    ),
}
# style sheets of the common parts (the {names} are colours above)
INFO_BAR = ('background: {info_bg}; color: {info_text}; border: 1px solid {info_border};'
            'border-radius: 3px; padding: 4px;')
WARNING_BAR = ('background: {warn_bg}; color: {warn_text}; border: 1px solid {warn_border};'
               'border-radius: 3px; padding: 4px;')
PRIMARY_BUTTON = ('QPushButton {{ background-color: {accent}; color: {accent_text}; border: none; '
                  'font-weight: bold; }} QPushButton:hover {{ background-color: {accent_hover}; }} '
                  'QPushButton:disabled {{ background-color: {border}; color: {muted}; }}')
HINT = 'color: {muted}'

# the style sheet of the whole program ({names}: colours above; {chevron}: a small arrow in the
# colour of the text; {check}: the tick of a check box). Combo boxes, spin boxes, check boxes and group boxes keep the drawing of
# the Fusion style (with the colours of the theme): it fits, and keeps their arrows and sizes.
APP_STYLE = """
QMainWindow, QDialog {{ background: {window}; }}
QToolBar {{ background: {window}; border: none; border-bottom: 1px solid {border}; padding: 3px 6px; spacing: 3px; }}
QToolBar::separator {{ background: {border}; width: 1px; margin: 5px 6px; }}
QToolButton {{ border: 1px solid transparent; border-radius: 6px; padding: 4px 6px; color: {text}; }}
QToolButton:hover {{ background: {surface_alt}; border-color: {border}; }}
QToolButton:pressed, QToolButton:checked {{ background: {selection_bg}; border-color: {border}; }}
QToolButton[popupMode="2"] {{ padding-right: 18px; }}
QToolButton::menu-indicator {{ image: url({chevron}); subcontrol-origin: padding;
    subcontrol-position: center right; right: 4px; width: 10px; height: 10px; }}
QMenuBar {{ background: {window}; color: {text}; }}
QMenuBar::item:selected {{ background: {surface_alt}; border-radius: 4px; }}
QMenu {{ background: {surface}; color: {text}; border: 1px solid {border}; padding: 4px; }}
QMenu::item {{ padding: 5px 22px 5px 10px; border-radius: 5px; }}
QMenu::item:selected {{ background: {accent}; color: {accent_text}; }}
QMenu::item:disabled {{ color: {muted}; }}
QMenu::separator {{ height: 1px; background: {border}; margin: 4px 6px; }}
QPushButton {{ background: {surface}; color: {text}; border: 1px solid {border}; border-radius: 7px;
    padding: 5px 14px; }}
QPushButton:hover {{ background: {surface_alt}; }}
QPushButton:pressed, QPushButton:checked {{ background: {selection_bg}; }}
QPushButton:disabled {{ color: {muted}; background: {surface_alt}; }}
QPushButton[compact="true"] {{ padding: 3px 2px; border-radius: 6px; }}
QLineEdit {{ background: {surface}; color: {text}; border: 1px solid {border}; border-radius: 6px;
    padding: 3px 6px; selection-background-color: {accent}; selection-color: {accent_text}; }}
QLineEdit:focus {{ border: 1px solid {accent}; }}
QLineEdit:disabled {{ color: {muted}; background: {surface_alt}; }}
QTextEdit, QPlainTextEdit {{ background: {surface}; color: {text}; border: 1px solid {border}; border-radius: 6px; }}
QTreeView, QListView, QTableView {{ background: {surface}; color: {text}; border: 1px solid {border};
    border-radius: 8px; alternate-background-color: {surface_alt}; gridline-color: {border}; outline: none;
    selection-background-color: {selection_bg}; selection-color: {selection_text}; }}
QTreeView {{ show-decoration-selected: 1; }}
QTreeView::item, QListView::item {{ padding: 2px 2px; }}
QTreeView::item:selected, QListView::item:selected, QTableView::item:selected {{
    background: {selection_bg}; color: {selection_text}; }}
QTreeView::branch:selected {{ background: {selection_bg}; }}
QTreeView::branch:has-children:closed {{ image: url({branch_closed}); }}
QTreeView::branch:has-children:open {{ image: url({branch_open}); }}
QHeaderView::section {{ background: {surface}; color: {muted}; border: none; border-bottom: 1px solid {border};
    border-right: 1px solid {border}; padding: 4px 6px; font-weight: 600; }}
QHeaderView::section:last {{ border-right: none; }}
QTableCornerButton::section {{ background: {surface}; border: none; }}
QTabWidget::pane {{ border: 1px solid {border}; border-radius: 8px; top: -1px; background: {surface}; }}
QTabBar::tab {{ background: transparent; color: {muted}; padding: 6px 14px; border: none;
    border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {text}; border-bottom: 2px solid {accent}; }}
QTabBar::tab:hover {{ color: {text}; }}
QSplitter::handle {{ background: {window}; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {border}; border-radius: 4px; min-height: 24px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {border}; border-radius: 4px; min-width: 24px; }}
QScrollBar::handle:hover {{ background: {muted}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QToolTip {{ background: {surface}; color: {text}; border: 1px solid {border}; padding: 4px; }}
QCheckBox::indicator, QAbstractItemView::indicator {{ width: 13px; height: 13px; border: 1px solid {control_border};
    border-radius: 4px; background: {surface}; }}
QCheckBox::indicator:checked, QAbstractItemView::indicator:checked {{ background: {accent}; border-color: {accent};
    image: url({check}); }}
QCheckBox::indicator:disabled, QAbstractItemView::indicator:disabled {{ background: {surface_alt}; border-color: {border}; }}
QCheckBox::indicator:checked:disabled, QAbstractItemView::indicator:checked:disabled {{ image: url({check_off}); }}
QRadioButton::indicator {{ width: 13px; height: 13px; border: 1px solid {control_border}; border-radius: 7px;
    background: {surface}; }}
QRadioButton::indicator:checked {{ border-color: {accent}; background: qradialgradient(cx:0.5, cy:0.5, radius:0.5,
    fx:0.5, fy:0.5, stop:0 {accent_text}, stop:0.32 {accent_text}, stop:0.42 {accent}, stop:1 {accent}); }}
QRadioButton::indicator:disabled {{ background: {surface_alt}; border-color: {border}; }}
QRadioButton::indicator:checked:disabled {{ background: qradialgradient(cx:0.5, cy:0.5, radius:0.5,
    fx:0.5, fy:0.5, stop:0 {muted}, stop:0.32 {muted}, stop:0.42 {surface_alt}, stop:1 {surface_alt}); }}
"""

# the colours that items of lists and trees take from the theme, per role (see track_item_colors)
ITEM_COLORS = {Qt.ItemDataRole.ForegroundRole: ('status_ok', 'status_partial', 'status_bad', 'row_done_text'),
               Qt.ItemDataRole.BackgroundRole: ('batch_bg', 'row_done_bg', 'row_sample_bg')}


class _Notifier(QObject):
    changed = pyqtSignal(bool)


_state = {'dark': False, 'notifier': None, 'listening': False}
_styled = weakref.WeakKeyDictionary()       # widget -> style sheet template
_models = weakref.WeakSet()                 # models whose item colours follow the theme
_canvases = weakref.WeakSet()               # plots that follow the theme
ICON_FOLDER = Path(__file__).resolve().parent / 'resources' / 'icons'


# ---- the chosen mode ----------------------------------------------------------------------------
def mode() -> str:
    value = QSettings().value(SETTINGS_KEY, DEFAULT_MODE, type=str)
    return value if value in MODES else DEFAULT_MODE


def set_mode(value: str):
    if value not in MODES:
        raise ValueError(f'unknown theme {value!r}')
    QSettings().setValue(SETTINGS_KEY, value)


def is_dark() -> bool:
    return _state['dark']


def colors() -> dict:
    return COLORS['ciemny' if is_dark() else 'jasny']


def color(name: str) -> QColor:
    return QColor(colors()[name])


def css(template: str) -> str:
    return template.format(**colors())


def notifier() -> _Notifier:
    if _state['notifier'] is None:
        _state['notifier'] = _Notifier()
    return _state['notifier']


def on_change(callback):
    notifier().changed.connect(callback)


# ---- widgets and item colours that follow the theme -----------------------------------------------
def style(widget, template: str):
    """widget.setStyleSheet(template with the colours of the theme), again after every change."""
    if template:
        _styled[widget] = template
    else:
        _styled.pop(widget, None)
    widget.setStyleSheet(css(template) if template else '')
    return widget


def track_item_colors(model):
    """
    Item colours of the model that come from the theme (ITEM_COLORS) are swapped for the same
    colour of the new theme when it changes; other colours (e.g. of the curves) stay.
    """
    _models.add(model)
    return model


def _swap_item_colors(model, old: dict, new: dict):
    swaps = {role: {QColor(old[name]).name(QColor.HexArgb): QColor(new[name]) for name in names}
             for role, names in ITEM_COLORS.items()}

    def visit(parent):
        for row in range(model.rowCount(parent)):
            for column in range(model.columnCount(parent)):
                index = model.index(row, column, parent)
                for role, table in swaps.items():
                    brush = model.data(index, role)
                    if isinstance(brush, (QBrush, QColor)):
                        current = brush.color() if isinstance(brush, QBrush) else brush
                        replacement = table.get(current.name(QColor.HexArgb))
                        if replacement is not None:
                            model.setData(index, QBrush(replacement), role)
            if model.hasChildren(model.index(row, 0, parent)):
                visit(model.index(row, 0, parent))

    from PyQt5.QtCore import QModelIndex
    visit(QModelIndex())


# ---- plots ------------------------------------------------------------------------------------------
# In the dark theme a plot on the screen swaps the colours matplotlib draws by default for dark ones,
# just before it is drawn: the white backgrounds, the black texts, axes and ticks, the legend frame
# and the pure blue curves of the analysis windows. The other colours (the curves, the markers,
# the ranges) stay. The original colours are remembered; light_plot() puts them back for a file.
PLOT_RULES = (            # (kind of artist, property, theme colours it may have)
    ('Text', 'color', ('plot_text',)),
    ('Line2D', 'color', ('plot_axis', 'plot_blue')),
    ('Line2D', 'markeredgecolor', ('plot_axis', 'plot_blue')),
    ('Line2D', 'markerfacecolor', ('plot_axis', 'plot_blue')),
    ('Patch', 'facecolor', ('plot_bg',)),
    ('Patch', 'edgecolor', ('plot_axis', 'plot_legend_edge')),
)


def follow_plot(canvas):
    """The plot of this canvas is drawn in the colours of the theme (Mini Origin does not use it)."""
    draw = canvas.draw

    def themed_draw(*args, **kwargs):
        _style_figure(canvas.figure)
        return draw(*args, **kwargs)
    canvas.draw = themed_draw
    _canvases.add(canvas)
    return canvas


@contextmanager
def light_plot(figure):
    """Inside: the figure has the colours of the light theme (as always), e.g. to save it."""
    figure._theme_hold = True
    try:
        _restore_plot(figure)
        yield figure
    finally:
        figure._theme_hold = False


def _rule_table():
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.text import Text
    kinds = {'Text': Text, 'Line2D': Line2D, 'Patch': Patch}
    table = []
    for kind, prop, names in PLOT_RULES:
        swaps = {_rgb(COLORS['jasny'][name]): COLORS['ciemny'][name] for name in names}
        table.append((kinds[kind], prop, swaps))
    return table


def _rgb(value):
    from matplotlib.colors import to_rgba
    try:
        rgba = to_rgba(value)
    except (ValueError, TypeError):
        return None
    if rgba[3] == 0:                       # 'none' / transparent: nothing to swap
        return None
    return tuple(round(c, 4) for c in rgba[:3])


def _same_color(a, b) -> bool:
    from matplotlib.colors import to_rgba
    try:
        return all(abs(x - y) < 1e-4 for x, y in zip(to_rgba(a), to_rgba(b)))
    except (ValueError, TypeError):
        return a == b


def _plot_artists(figure):
    artists = figure.findobj()
    for artist in list(artists):
        patch = getattr(artist, 'get_bbox_patch', lambda: None)()     # the box around a text
        if patch is not None:
            artists.append(patch)
    return artists


def _style_figure(figure):
    if getattr(figure, '_theme_hold', False):
        return
    memo = figure.__dict__.get('_theme_memo') or {}
    if not is_dark():
        if memo:
            _restore_plot(figure)
            figure._theme_memo = {}
        return
    from matplotlib.colors import to_rgba
    table = _rule_table()
    kept = {}
    for artist in _plot_artists(figure):
        for kind, prop, swaps in table:
            if not isinstance(artist, kind):
                continue
            if prop.startswith('marker') and getattr(artist, f'_{prop}', None) in ('auto', None):
                continue                   # the markers follow the line colour by themselves
            key = (id(artist), prop)
            current = getattr(artist, f'get_{prop}')()
            entry = memo.get(key)
            if entry is not None and entry[0] is artist and _same_color(current, entry[3]):
                kept[key] = entry          # already in the dark colour
                continue
            dark = swaps.get(_rgb(current))
            if dark is None:
                continue
            getattr(artist, f'set_{prop}')(to_rgba(dark, to_rgba(current)[3]))
            kept[key] = (artist, prop, current, getattr(artist, f'get_{prop}')())
    figure._theme_memo = kept


def _restore_plot(figure):
    for artist, prop, original, applied in (figure.__dict__.get('_theme_memo') or {}).values():
        getattr(artist, f'set_{prop}')(original)


# ---- icons ----------------------------------------------------------------------------------------
# Line icons: Tabler Icons (MIT, gui/resources/icons/tabler/LICENSE.txt) and the program's own,
# drawn in the same style (gui/resources/icons/custom). They are drawn in the colour of the theme
# when they are shown, so they follow a change of the theme by themselves. Names of the old
# resources (Fugue, My_icons) are kept: theme.icon(':disk.png') gives the line icon for it.
ICONS = {
    ':file-load.png': 'tabler/file-plus', ':folder-load.png': 'tabler/folder-open',
    ':leaf_arrow.png': 'tabler/file-import', ':leaf_plus.png': 'tabler/device-floppy',
    ':file-delete.png': 'tabler/file-minus', ':file-copy.png': 'tabler/copy', ':tag.png': 'tabler/tag',
    ':select-samples.png': 'tabler/flask', ':select-experiments.png': 'tabler/list-check',
    ':expand.png': 'tabler/list-tree', ':parameters.png': 'tabler/adjustments-horizontal',
    ':set_ecsa.png': 'custom/set_ecsa', ':double_layer_analysis.png': 'custom/double_layer_analysis',
    ':overpotential_analysis.png': 'custom/overpotential_analysis', ':tafel_analysis.png': 'custom/tafel_analysis',
    ':chronopoint_analysis.png': 'custom/chronopoint_analysis', ':group.png': 'tabler/math-avg',
    ':mini_origin.png': 'tabler/chart-dots', ':dear_eis.png': 'custom/dear_eis',
    ':disk.png': 'tabler/table-export', ':lab_plot.png': 'custom/lab_plot', ':save_hd5.png': 'custom/save_hd5',
    ':origin.ico': 'custom/origin', ':zview.png': 'custom/zview', ':plus-button.png': 'tabler/circle-plus', ':minus-button.png': 'tabler/circle-minus',
    'menu:Analizy': 'tabler/chart-line', 'menu:Eksport': 'tabler/file-export',
}
# the plot toolbar (matplotlib's image names)
PLOT_ICONS = {'home.png': 'tabler/home', 'back.png': 'tabler/arrow-left', 'forward.png': 'tabler/arrow-right',
              'move.png': 'tabler/arrows-move', 'zoom_to_rect.png': 'tabler/zoom-in',
              'subplots.png': 'tabler/adjustments', 'qt4_editor_options.png': 'tabler/pencil',
              'filesave.png': 'tabler/device-floppy'}
# an icon in a colour of its own (e.g. red "remove"), else the colour of the text
ICON_COLORS = {':minus-button.png': 'status_bad', ':plus-button.png': 'status_ok'}


class _LineIconEngine(QIconEngine):
    """Draws an SVG line icon in the colour of the theme at the moment it is shown."""

    def __init__(self, svg: str, color_name: str = 'text'):
        super().__init__()
        self.svg, self.color_name = svg, color_name

    def _color(self, mode) -> str:
        if mode == QIcon.Mode.Disabled:
            return colors()['muted']
        if mode == QIcon.Mode.Selected and self.color_name == 'text':
            return colors()['accent_text']             # on the blue of a selected menu item
        return colors()[self.color_name]

    def paint(self, painter, rect, mode, state):
        from PyQt5.QtSvg import QSvgRenderer
        svg = self.svg.replace('currentColor', self._color(mode))
        QSvgRenderer(QByteArray(svg.encode('utf-8'))).render(painter, QRectF(rect))

    def pixmap(self, size, mode, state):
        pixmap = QPixmap(size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.paint(painter, QRect(QPoint(0, 0), size), mode, state)
        painter.end()
        return pixmap

    def clone(self):
        return _LineIconEngine(self.svg, self.color_name)


def _svg(name: str) -> str | None:
    path = ICON_FOLDER / f'{name}.svg'
    return path.read_text(encoding='utf-8') if path.exists() else None


def icon(name: str) -> QIcon:
    """The line icon for a resource name (see ICONS); the old resource when there is none."""
    svg = _svg(ICONS.get(name, ''))
    if svg is None:
        return QIcon(name)
    return QIcon(_LineIconEngine(svg, ICON_COLORS.get(name, 'text')))


def plot_toolbar_icon(image_name: str):
    """The line icon for a button of the plot toolbar, or None (then matplotlib's own)."""
    svg = _svg(PLOT_ICONS.get(image_name, ''))
    return QIcon(_LineIconEngine(svg)) if svg is not None else None


def _mark_file(name: str, path_d: str, color: str) -> str:
    """
    A small mark for the style sheet (the arrow of a menu button, the tick of a check box) in one
    colour: style sheets take a file, so it is written once to a temporary folder of the program.
    """
    folder = _state.get('folder')
    if folder is None:
        folder = _state['folder'] = tempfile.mkdtemp(prefix='gamry_motyw_')
        atexit.register(shutil.rmtree, folder, True)
    path = Path(folder) / f'{name}_{QColor(color).name().lstrip("#")}.svg'
    if not path.exists():
        path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
                        f'fill="none" stroke="{QColor(color).name()}" stroke-width="2.5" stroke-linecap="round" '
                        f'stroke-linejoin="round"><path d="{path_d}"/></svg>', encoding='utf-8')
    return path.as_posix()


def palette() -> QPalette:
    """The Qt palette of the theme (Fusion draws the controls with it)."""
    c = colors()
    p = QPalette()
    roles = {QPalette.Window: c['window'], QPalette.WindowText: c['text'], QPalette.Base: c['surface'],
             QPalette.AlternateBase: c['surface_alt'], QPalette.Text: c['text'], QPalette.Button: c['surface'],
             QPalette.ButtonText: c['text'], QPalette.Highlight: c['accent'], QPalette.HighlightedText: c['accent_text'],
             QPalette.ToolTipBase: c['surface'], QPalette.ToolTipText: c['text'], QPalette.PlaceholderText: c['muted'],
             QPalette.Link: c['accent'], QPalette.BrightText: c['accent_text'],
             QPalette.Light: c['surface'], QPalette.Midlight: c['surface_alt'], QPalette.Mid: c['border'],
             QPalette.Dark: c['border'], QPalette.Shadow: c['border']}
    for role, value in roles.items():
        p.setColor(role, QColor(value))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor(c['muted']))
    return p


def _apply_look(app):
    """Fusion style, the palette and the style sheet of the current colours."""
    if app is None:
        return
    if not _state.get('fusion'):                       # once (with a style sheet the name reads '')
        _state['style'] = _Style(QStyleFactory.create('Fusion'))
        app.setStyle(_state['style'])
        _state['fusion'] = True
    app.setPalette(palette())
    c = colors()
    tick = 'M5 12l5 5l10 -10'
    # the arrows of tree branches drawn by the style sheet: with only a background for the selected
    # branch, Qt drew no arrow in a selected row
    app.setStyleSheet(APP_STYLE.format(chevron=_mark_file('chevron', 'M6 9l6 6l6 -6', c['text']),
                                       branch_open=_mark_file('chevron', 'M6 9l6 6l6 -6', c['muted']),
                                       branch_closed=_mark_file('chevron_right', 'M9 6l6 6l-6 6', c['muted']),
                                       check=_mark_file('check', tick, c['accent_text']),
                                       check_off=_mark_file('check', tick, c['muted']), **c))


class _Style(QProxyStyle):
    """Fusion with the question mark of message boxes as a line icon (Fusion's is dark on dark)."""

    def standardIcon(self, which, option=None, widget=None):
        if which == QStyle.StandardPixmap.SP_MessageBoxQuestion:
            return QIcon(_LineIconEngine(_svg('tabler/help-circle'), 'accent'))
        return super().standardIcon(which, option, widget)


# ---- applying the theme ---------------------------------------------------------------------------
def apply_theme(app=None):
    """Use the chosen mode now (also after Widok → Motyw), without a restart."""
    app = app or QApplication.instance()
    chosen = mode()
    _macos_set_appearance(None if chosen == 'system' else chosen)
    if app is not None and not _state['listening']:
        app.paletteChanged.connect(_system_changed)    # the system switched light / dark
        _state['listening'] = True
    _update(app, first=not _state.get('applied'))
    _state['applied'] = True


def _system_changed(*args):
    if not _state.get('applying'):                     # not the palette set by the theme itself
        _update(QApplication.instance())


def _update(app=None, first=False):
    chosen = mode()
    dark = (chosen == 'ciemny') or (chosen == 'system' and _system_is_dark())
    if dark == _state['dark'] and not first:
        return
    old, new = COLORS['ciemny' if _state['dark'] else 'jasny'], COLORS['ciemny' if dark else 'jasny']
    _state['dark'] = dark
    _state['applying'] = True
    try:
        _apply_look(app)
    finally:
        _state['applying'] = False
    for widget, template in list(_styled.items()):
        try:
            widget.setStyleSheet(css(template))
        except RuntimeError:                       # the window was closed and deleted
            _styled.pop(widget, None)
    if old is not new:
        for model in list(_models):
            try:
                _swap_item_colors(model, old, new)
            except RuntimeError:
                _models.discard(model)
    for canvas in list(_canvases):
        try:
            canvas.draw_idle()                     # restyled just before it is drawn
        except RuntimeError:
            _canvases.discard(canvas)
    notifier().changed.emit(dark)


# ---- macOS: native light / dark appearance through the Cocoa API (ctypes) ------------------------
def _on_cocoa() -> bool:
    return sys.platform == 'darwin' and QApplication.platformName() == 'cocoa'


def _objc():
    objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library('objc'))
    ctypes.cdll.LoadLibrary(ctypes.util.find_library('AppKit'))
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.sel_registerName.restype = ctypes.c_void_p
    return objc


def _send(objc, receiver, selector, *args, restype=ctypes.c_void_p, argtypes=()):
    function = ctypes.CFUNCTYPE(restype, ctypes.c_void_p, ctypes.c_void_p, *argtypes)(('objc_msgSend', objc))
    return function(receiver, objc.sel_registerName(selector.encode()), *args)


def _ns_string(objc, text: bytes):
    return _send(objc, objc.objc_getClass(b'NSString'), 'stringWithUTF8String:', text, argtypes=(ctypes.c_char_p,))


def _macos_set_appearance(chosen):
    """'jasny', 'ciemny' or None (the system's): the look of the native controls of the program."""
    if not _on_cocoa():
        return
    try:
        objc = _objc()
        nsapp = _send(objc, objc.objc_getClass(b'NSApplication'), 'sharedApplication')
        appearance = None
        if chosen:
            name = {'jasny': b'NSAppearanceNameAqua', 'ciemny': b'NSAppearanceNameDarkAqua'}[chosen]
            appearance = _send(objc, objc.objc_getClass(b'NSAppearance'), 'appearanceNamed:',
                               _ns_string(objc, name), argtypes=(ctypes.c_void_p,))
        _send(objc, nsapp, 'setAppearance:', appearance, argtypes=(ctypes.c_void_p,))
    except Exception:                    # never stop the program because of the look
        pass


def _system_is_dark() -> bool:
    """
    Is the system in dark mode (macOS); False elsewhere or when it cannot be read. Read from the
    appearance the program has now (in the mode "system" it is the system's, the same that Qt
    follows), else from the user's setting.
    """
    if sys.platform != 'darwin':
        return False
    try:
        objc = _objc()
        if _on_cocoa():
            nsapp = _send(objc, objc.objc_getClass(b'NSApplication'), 'sharedApplication')
            appearance = _send(objc, nsapp, 'effectiveAppearance')
            name = _send(objc, appearance, 'name') if appearance else None
            if name:
                return b'Dark' in (_send(objc, name, 'UTF8String', restype=ctypes.c_char_p) or b'')
        defaults = _send(objc, objc.objc_getClass(b'NSUserDefaults'), 'standardUserDefaults')
        value = _send(objc, defaults, 'stringForKey:', _ns_string(objc, b'AppleInterfaceStyle'),
                      argtypes=(ctypes.c_void_p,))
        if not value:
            return False
        return b'Dark' in (_send(objc, value, 'UTF8String', restype=ctypes.c_char_p) or b'')
    except Exception:
        return False
