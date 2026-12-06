"""
The theme of the program: light, dark or the same as the system (Widok → Motyw). One place for the
colours of the windows: the bars, the highlighted buttons, the colours of the samples in the lists.

The light colours are the ones the program always used. The colours of the curves and of the data
are not part of the theme, and nothing here changes a calculation or an export.

    theme.apply_theme(app)            at start and after set_mode(); also follows the system
    theme.style(widget, template)     a style sheet with {names} from COLORS, kept up to date
    theme.color('status_ok')          one colour (QColor) of the current theme
    theme.track_item_colors(model)    item colours set from the theme follow a change of the theme
    theme.on_change(callback)         callback(dark: bool) after every change
    theme.follow_plot(canvas)         a plot on the screen in the colours of the theme
    with theme.light_plot(figure):    ... saved in the colours of today, whatever the theme

On macOS the native controls (buttons, lists, file dialogs) are switched as well, through the
Cocoa API called with ctypes (no extra package). Elsewhere the theme sets only the colours here.
"""
import ctypes
import ctypes.util
import sys
import weakref
from contextlib import contextmanager

from PyQt5.QtCore import QObject, QSettings, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor
from PyQt5.QtWidgets import QApplication

SETTINGS_KEY = 'wyglad/motyw'
MODES = {'jasny': 'Jasny', 'ciemny': 'Ciemny', 'system': 'Zgodny z systemem'}
DEFAULT_MODE = 'system'

COLORS = {
    'jasny': dict(
        accent='#2563EB', accent_text='white',                                 # the main action of a window
        info_bg='#e8f0fe', info_text='#1e3a8a', info_border='#bfd3f6',        # light-blue bar
        warn_bg='#fff3b0', warn_text='#4a3b00', warn_border='#e0c200',        # yellow bar
        muted='gray',                                                         # hints
        status_ok='green', status_partial='yellow', status_bad='red',         # samples: processed or not
        batch_bg='green',                                                     # a sample after "process all"
        row_done_bg='#D4EDDA', row_done_text='#155724', row_sample_bg='#E2E3E5',   # analysed in a window
        # plots: the colours matplotlib draws with (see follow_plot); the files always get these
        plot_bg='white', plot_text='black', plot_axis='black', plot_legend_edge='0.8', plot_blue='blue',
    ),
    'ciemny': dict(
        accent='#3B82F6', accent_text='white',
        info_bg='#1E2A44', info_text='#C7D8F8', info_border='#2F4A7A',
        warn_bg='#3A3212', warn_text='#F5E08A', warn_border='#6B5A1A',
        muted='#9AA3AE',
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
PRIMARY_BUTTON = 'background-color: {accent}; color: {accent_text}; font-weight: bold; padding: 5px;'
HINT = 'color: {muted}'

# the colours that items of lists and trees take from the theme, per role (see track_item_colors)
ITEM_COLORS = {Qt.ItemDataRole.ForegroundRole: ('status_ok', 'status_partial', 'status_bad', 'row_done_text'),
               Qt.ItemDataRole.BackgroundRole: ('batch_bg', 'row_done_bg', 'row_sample_bg')}


class _Notifier(QObject):
    changed = pyqtSignal(bool)


_state = {'dark': False, 'notifier': None, 'listening': False}
_styled = weakref.WeakKeyDictionary()       # widget -> style sheet template
_models = weakref.WeakSet()                 # models whose item colours follow the theme
_canvases = weakref.WeakSet()               # plots that follow the theme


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


# ---- applying the theme ---------------------------------------------------------------------------
def apply_theme(app=None):
    """Use the chosen mode now (also after Widok → Motyw), without a restart."""
    app = app or QApplication.instance()
    chosen = mode()
    _macos_set_appearance(None if chosen == 'system' else chosen)
    if app is not None and not _state['listening']:
        app.paletteChanged.connect(_system_changed)    # the system switched light / dark
        _state['listening'] = True
    _update()


def _system_changed(*args):
    _update()


def _update():
    chosen = mode()
    dark = (chosen == 'ciemny') or (chosen == 'system' and _system_is_dark())
    if dark == _state['dark']:
        return
    old, new = COLORS['ciemny' if _state['dark'] else 'jasny'], COLORS['ciemny' if dark else 'jasny']
    _state['dark'] = dark
    for widget, template in list(_styled.items()):
        try:
            widget.setStyleSheet(css(template))
        except RuntimeError:                       # the window was closed and deleted
            _styled.pop(widget, None)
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
