"""Theme (gui/theme.py): light / dark / as the system, switched without a restart."""
import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QStandardItem, QStandardItemModel


@pytest.fixture
def theme(qapp):
    """The theme module; the test may switch to dark, afterwards it is light again."""
    from gui import theme
    previous = theme.mode()
    yield theme
    theme.set_mode('jasny')
    theme.apply_theme(qapp)
    theme.set_mode(previous)


def test_light_colours_bars_and_plots_as_before(theme):
    light = theme.COLORS['jasny']
    assert (light['info_bg'], light['info_text'], light['info_border']) == ('#e8f0fe', '#1e3a8a', '#bfd3f6')
    assert (light['warn_bg'], light['warn_text'], light['warn_border']) == ('#fff3b0', '#4a3b00', '#e0c200')
    assert light['accent'] == '#2563EB'
    # plots: matplotlib's own colours, so the saved files are as they always were
    assert (light['plot_bg'], light['plot_text'], light['plot_axis']) == ('white', 'black', 'black')
    assert set(theme.COLORS['ciemny']) == set(light)          # every colour has a dark version


def test_mode_is_remembered_and_checked(theme):
    theme.set_mode('ciemny')
    assert theme.mode() == 'ciemny'
    with pytest.raises(ValueError):
        theme.set_mode('niebieski')
    assert theme.mode() == 'ciemny'


def test_switching_restyles_bars_and_buttons_at_once(theme, qapp):
    from PyQt5.QtWidgets import QPushButton
    from gui.analyses.analysis_frame import InfoBar, make_primary, plain
    from gui.dialogs.area_warning import AreaWarning
    theme.set_mode('jasny'); theme.apply_theme(qapp)
    bar, warning, button, other = InfoBar('x'), AreaWarning({}), make_primary(QPushButton('a')), QPushButton('b')
    plain(make_primary(other))                                 # back to the default look: not restyled
    assert '#e8f0fe' in bar.styleSheet() and '#fff3b0' in warning.styleSheet()
    assert '#2563EB' in button.styleSheet()
    theme.set_mode('ciemny'); theme.apply_theme(qapp)
    assert theme.is_dark()
    assert theme.COLORS['ciemny']['info_bg'] in bar.styleSheet()
    assert theme.COLORS['ciemny']['warn_bg'] in warning.styleSheet()
    assert theme.COLORS['ciemny']['accent'] in button.styleSheet()
    assert other.styleSheet() == ''
    theme.set_mode('jasny'); theme.apply_theme(qapp)
    assert '#e8f0fe' in bar.styleSheet() and '#2563EB' in button.styleSheet()


def test_item_colours_of_the_theme_follow_it_others_stay(theme, qapp):
    theme.set_mode('jasny'); theme.apply_theme(qapp)
    model = theme.track_item_colors(QStandardItemModel())
    sample, curve = QStandardItem('próbka'), QStandardItem('krzywa')
    sample.setForeground(theme.color('status_partial'))
    sample.setBackground(theme.color('row_sample_bg'))
    child = QStandardItem('pomiar'); child.setForeground(theme.color('status_ok'))
    sample.appendRow(child)
    curve.setForeground(theme.color('accent'))                 # not an item colour of the theme
    curve.setBackground(theme.QColor('#123456'))               # e.g. the colour of a curve
    model.appendRow(sample); model.appendRow(curve)
    theme.set_mode('ciemny'); theme.apply_theme(qapp)
    dark = theme.COLORS['ciemny']
    assert sample.foreground().color().name().lower() == dark['status_partial'].lower()
    assert sample.background().color().name().lower() == dark['row_sample_bg'].lower()
    assert child.foreground().color().name().lower() == dark['status_ok'].lower()
    assert curve.foreground().color().name().lower() == '#2563eb'
    assert curve.background().color().name() == '#123456'
    theme.set_mode('jasny'); theme.apply_theme(qapp)
    assert sample.foreground().color() == theme.QColor(theme.COLORS['jasny']['status_partial'])
    assert child.foreground().color() == theme.QColor(theme.COLORS['jasny']['status_ok'])


def test_sample_status_colours_in_the_main_window(theme, qapp, main_window):
    from conftest import input_files
    theme.set_mode('ciemny'); theme.apply_theme(qapp)
    main_window.experiment_panel.load_data(input_files('HER_#1_#1.DTA'))
    item = main_window.experiment_panel.model.item(0)
    assert item.foreground().color().name().lower() in {theme.COLORS['ciemny'][k].lower()
                                                        for k in ('status_ok', 'status_partial', 'status_bad')}


def test_view_menu_has_the_theme_choice(theme, qapp, main_window):
    actions = {a.data(): a for a in main_window.theme_actions.actions()}
    assert list(actions) == ['jasny', 'ciemny', 'system']
    actions['ciemny'].trigger()
    assert theme.mode() == 'ciemny' and theme.is_dark() and actions['ciemny'].isChecked()
    actions['jasny'].trigger()
    assert theme.mode() == 'jasny' and not theme.is_dark()


# ---- plots: dark on the screen, the files always as in the light theme ---------------------------
def _hex(color):
    from matplotlib.colors import to_hex
    return to_hex(color)


def _main_plot(qapp):
    from conftest import load_experiments
    from gui.plots.plotting_area import PlottingArea
    area = PlottingArea()
    area.Canvas.plot_experiments([(e, f'C{i}') for i, e in enumerate(load_experiments('HER_#1_#[12].DTA'))])
    area.Canvas.draw()
    area.Canvas._keep_parent = area          # the panel owns the canvas: keep it alive in the test
    return area.Canvas


def test_plot_follows_the_theme_curves_keep_their_colours(theme, qapp):
    theme.set_mode('jasny'); theme.apply_theme(qapp)
    canvas = _main_plot(qapp)
    ax = canvas.figure.axes[0]
    curves = [_hex(line.get_color()) for line in ax.get_lines()]
    assert _hex(canvas.figure.get_facecolor()) == '#ffffff'
    theme.set_mode('ciemny'); theme.apply_theme(qapp)
    canvas.draw()
    dark = theme.COLORS['ciemny']
    assert _hex(canvas.figure.get_facecolor()) == dark['plot_bg'].lower()
    assert _hex(ax.get_facecolor()) == dark['plot_bg'].lower()
    assert _hex(ax.xaxis.label.get_color()) == dark['plot_text'].lower()
    assert all(_hex(t.get_color()) == dark['plot_text'].lower() for t in ax.get_xticklabels())
    assert [_hex(line.get_color()) for line in ax.get_lines()] == curves      # data colours stay
    theme.set_mode('jasny'); theme.apply_theme(qapp)
    canvas.draw()
    assert _hex(canvas.figure.get_facecolor()) == '#ffffff'
    assert _hex(ax.xaxis.label.get_color()) == '#000000'


def test_saved_plot_is_the_same_in_the_dark_theme(theme, qapp, tmp_path):
    import numpy as np
    from matplotlib.image import imread
    from gui.plots.save_plot import write_figure
    theme.set_mode('jasny'); theme.apply_theme(qapp)
    canvas = _main_plot(qapp)
    canvas.figure.set_size_inches(6, 4, forward=False)
    write_figure(canvas, str(tmp_path / 'jasny.png'), dpi=80, file_format='png')
    write_figure(canvas, str(tmp_path / 'jasny_cm.png'), size_cm=(10, 7), dpi=80, file_format='png', trim=True)
    theme.set_mode('ciemny'); theme.apply_theme(qapp)
    canvas.draw()
    assert _hex(canvas.figure.get_facecolor()) != '#ffffff'                  # dark on the screen
    for name, kwargs in (('ciemny.png', {}), ('ciemny_cm.png', {'size_cm': (10, 7), 'trim': True})):
        write_figure(canvas, str(tmp_path / name), dpi=80, file_format='png', **kwargs)
    assert np.array_equal(imread(str(tmp_path / 'jasny.png')), imread(str(tmp_path / 'ciemny.png')))
    assert np.array_equal(imread(str(tmp_path / 'jasny_cm.png')), imread(str(tmp_path / 'ciemny_cm.png')))
    canvas.draw()                                                             # the screen is dark again
    assert _hex(canvas.figure.get_facecolor()) == theme.COLORS['ciemny']['plot_bg'].lower()


def test_mini_origin_stays_light(theme, qapp, no_modal_dialogs):
    from conftest import load_experiments
    from gui.analyses.mini_origin import MiniOriginDialog
    theme.set_mode('ciemny'); theme.apply_theme(qapp)
    dialog = MiniOriginDialog(load_experiments('HER_#1_#1.DTA'))
    dialog.canvas.draw()
    assert _hex(dialog.canvas.figure.get_facecolor()) == '#ffffff'


# ---- the look: Fusion, palette, style sheet, line icons ---------------------------------------------
def test_look_follows_the_theme(theme, qapp):
    theme.set_mode('jasny'); theme.apply_theme(qapp)
    assert theme._state['fusion']
    assert qapp.palette().window().color().name() == theme.COLORS['jasny']['window'].lower()
    assert theme.COLORS['jasny']['surface'] in qapp.styleSheet()
    theme.set_mode('ciemny'); theme.apply_theme(qapp)
    assert qapp.palette().window().color().name() == theme.COLORS['ciemny']['window'].lower()
    assert theme.COLORS['ciemny']['surface'] in qapp.styleSheet()


def _icon_colours(icon):
    image = icon.pixmap(24, 24).toImage()
    return {image.pixelColor(x, y).name() for x in range(24) for y in range(24) if image.pixelColor(x, y).alpha() == 255}


def test_line_icons_are_drawn_in_the_colour_of_the_theme(theme, qapp):
    from pathlib import Path
    for name in list(theme.ICONS.values()) + list(theme.PLOT_ICONS.values()):
        assert (theme.ICON_FOLDER / f'{name}.svg').exists(), name
    assert (theme.ICON_FOLDER / 'tabler' / 'LICENSE.txt').exists()
    icon = theme.icon(':file-load.png')
    theme.set_mode('jasny'); theme.apply_theme(qapp)
    assert theme.COLORS['jasny']['text'].lower() in _icon_colours(icon)
    theme.set_mode('ciemny'); theme.apply_theme(qapp)
    assert theme.COLORS['ciemny']['text'].lower() in _icon_colours(icon)     # the same icon, redrawn


def test_question_icon_and_disabled_marks_are_visible(theme, qapp):
    from PyQt5.QtWidgets import QStyle
    theme.set_mode('ciemny'); theme.apply_theme(qapp)
    question = qapp.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxQuestion)
    assert theme.COLORS['ciemny']['accent'].lower() in _icon_colours(question)
    assert 'indicator:checked:disabled' in qapp.styleSheet()


def test_old_icons_stay_in_the_program(theme):
    """Fugue and My_icons are not removed: the resources are still there (e.g. for a return)."""
    from PyQt5.QtGui import QIcon
    import gui.resources.qrc_resources  # noqa: F401
    for name in (':file-load.png', ':disk.png', ':tafel_analysis.png', ':origin.ico'):
        assert not QIcon(name).isNull(), name


def test_plot_toolbar_has_line_icons(theme, qapp):
    from gui.plots.plotting_area import PlottingArea
    area = PlottingArea()
    for name, action in area.toolbar._actions.items():
        assert not action.icon().isNull(), name
    assert theme.plot_toolbar_icon('home.png') is not None


def test_narrow_buttons_keep_their_text(theme, qapp):
    from gui.widgets.small_widgets import Selector
    theme.set_mode('jasny'); theme.apply_theme(qapp)
    selector = Selector({})
    for button in (selector.btn_add, selector.btn_add_all):
        assert button.property('compact') is True
        assert button.sizeHint().width() >= button.fontMetrics().horizontalAdvance(button.text())
