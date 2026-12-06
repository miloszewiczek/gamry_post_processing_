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


def test_light_colours_are_the_ones_the_program_always_had(theme):
    light = theme.COLORS['jasny']
    assert (light['accent'], light['accent_text']) == ('#2563EB', 'white')
    assert (light['info_bg'], light['info_text'], light['info_border']) == ('#e8f0fe', '#1e3a8a', '#bfd3f6')
    assert (light['warn_bg'], light['warn_text'], light['warn_border']) == ('#fff3b0', '#4a3b00', '#e0c200')
    assert (light['status_ok'], light['status_partial'], light['status_bad']) == ('green', 'yellow', 'red')
    assert (light['row_done_bg'], light['row_done_text'], light['row_sample_bg']) == ('#D4EDDA', '#155724', '#E2E3E5')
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
    assert sample.foreground().color() == theme.QColor('yellow')
    assert child.foreground().color() == theme.QColor('green')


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
