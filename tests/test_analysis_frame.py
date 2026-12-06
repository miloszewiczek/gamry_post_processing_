"""Common frame of the analysis windows: size, progress bar, buttons, toolbar, warnings."""
import pytest
from PyQt5.QtWidgets import QPushButton
from PyQt5.QtCore import Qt

from conftest import load_experiments


def tree(experiments):
    from core import ExperimentManager
    manager = ExperimentManager()
    for e in experiments:
        manager.add_experiment(e, e.folder)
    return manager, manager.construct_tree(experiments)


@pytest.fixture
def lsv_window(qapp):
    from gui.analyses.tafel import TafelAnalysisWindow
    lsv = load_experiments('HER_#1_*.DTA')[:2]
    lsv[0].set_area(0.196)
    manager, sample_tree = tree(lsv)
    return TafelAnalysisWindow(sample_tree, manager=manager), lsv


def test_fit_to_screen_never_larger_than_a_macbook_air(qapp):
    from PyQt5.QtWidgets import QDialog
    from gui.analyses.analysis_frame import fit_to_screen, MAX_WIDTH, MAX_HEIGHT
    dialog = QDialog()
    fit_to_screen(dialog, 1550, 900)
    assert dialog.width() <= MAX_WIDTH and dialog.height() <= MAX_HEIGHT
    screen = qapp.primaryScreen().availableGeometry()
    assert dialog.width() <= screen.width() and dialog.height() <= screen.height()


def test_every_window_fits(qapp, no_modal_dialogs):
    from gui.analyses.analysis_frame import MAX_WIDTH, MAX_HEIGHT
    from gui.analyses.double_layer import DoubleLayerDialog
    from gui.analyses.overpotentials import OverpotentialsWindow
    from gui.analyses.chronopoints import ChronopointsAnalysisWindow
    from gui.analyses.mean_calculator import MeanCalculator
    from gui.analyses.mini_origin import MiniOriginDialog
    cv = load_experiments('CV_ECSA_#1_*.DTA')[:2]
    lsv = load_experiments('HER_#1_*.DTA')[:2]
    chrono = load_experiments('CHRONOPOINTS_#1_#1*.DTA', process=False)[:1]
    windows = []
    manager, t = tree(cv); windows.append(DoubleLayerDialog(t, manager=manager))
    manager, t = tree(lsv); windows.append(OverpotentialsWindow(t, manager=manager))
    manager, t = tree(chrono); windows.append(ChronopointsAnalysisWindow(t, manager=manager))
    windows.append(MeanCalculator(None, lsv))
    windows.append(MiniOriginDialog(lsv, manager=manager))
    for window in windows:
        assert window.width() <= MAX_WIDTH and window.height() <= MAX_HEIGHT, type(window).__name__
        assert window.buttons.close_button.text() == 'Zamknij', type(window).__name__


def test_progress_is_shown_in_the_bar_and_the_title(lsv_window):
    window, lsv = lsv_window
    window.selector._move_all_to_right()
    core = window.tafel_analyzer
    core.start_analysis_queue()
    assert 'Pomiar 1 z 2' in core.info_bar.text() and lsv[0].file_name in core.info_bar.text()
    assert window.windowTitle().endswith('pomiar 1 z 2')


def test_close_button_closes_the_window(lsv_window):
    from PyQt5.QtWidgets import QDialog
    window, _ = lsv_window
    window.show()
    window.buttons.close_button.click()
    assert window.result() == QDialog.Rejected and not window.isVisible()


def test_buttons_do_not_react_to_enter(lsv_window):
    """Enter accepts the selection in the analysis queue; no button may take it."""
    window, _ = lsv_window
    for button in window.findChildren(QPushButton):
        if button.parent() is window or button in (window.tafel_analyzer.plot_btn, window.buttons.close_button):
            assert not button.autoDefault() and not button.isDefault()


def test_tafel_warns_about_missing_area(lsv_window):
    window, lsv = lsv_window
    assert window.area_warning.isVisibleTo(window)
    assert lsv[1].file_name in window.area_warning.text() and lsv[0].file_name not in window.area_warning.text()


def test_analysis_toolbar_polish_with_margins_button(qapp):
    from gui.plots.plotting_area import TafelCanvas, DoubleLayerCanvas, ChronopointCanvas
    for canvas_type in (TafelCanvas, DoubleLayerCanvas, ChronopointCanvas):
        canvas = canvas_type()
        tips = [a.toolTip() for a in canvas.toolbar.actions() if a.toolTip()]
        assert 'Marginesy wykresu' in tips and any(t.startswith('Zapisz wykres') for t in tips)
        assert canvas.toolbar.canvas is canvas


def test_analysis_windows_in_polish(qapp, no_modal_dialogs):
    """Titles, buttons and labels are Polish; abbreviations (CDL, ECSA, GEO, RHE…) stay."""
    from PyQt5.QtWidgets import QLabel, QGroupBox
    from gui.analyses.double_layer import DoubleLayerDialog
    from gui.analyses.overpotentials import OverpotentialsWindow
    from gui.analyses.tafel import TafelAnalysisWindow
    from gui.analyses.chronopoints import ChronopointsAnalysisWindow
    from gui.analyses.mean_calculator import MeanCalculator
    cv = load_experiments('CV_ECSA_#1_*.DTA')[:2]
    lsv = load_experiments('HER_#1_*.DTA')[:2]
    chrono = load_experiments('CHRONOPOINTS_#1_#1*.DTA', process=False)[:1]
    windows = []
    manager, t = tree(cv); windows.append(DoubleLayerDialog(t, manager=manager))
    manager, t = tree(lsv); windows.append(OverpotentialsWindow(t, manager=manager))
    manager, t = tree(lsv); windows.append(TafelAnalysisWindow(t, manager=manager))
    manager, t = tree(chrono); windows.append(ChronopointsAnalysisWindow(t, manager=manager))
    windows.append(MeanCalculator(None, lsv))
    english = ('Analysis', 'Calculate', 'Select', 'Save Final', 'Add to', 'Available', 'To analysis',
               'Reset', 'Mean curve', 'Curve Index', 'Tracker', 'Settings')
    for window in windows:
        texts = [window.windowTitle()]
        texts += [w.text() for w in window.findChildren(QPushButton) + window.findChildren(QLabel)]
        texts += [w.title() for w in window.findChildren(QGroupBox)]
        if hasattr(window, 'selector'):
            for proxy in (window.selector.left_proxy, window.selector.right_proxy):
                texts.append(str(proxy.headerData(0, Qt.Horizontal, Qt.DisplayRole)))
        for text in texts:
            assert not any(word in text for word in english), (type(window).__name__, text)
