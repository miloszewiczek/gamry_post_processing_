"""Regression tests for fixed bugs in the windows (Qt offscreen, message boxes recorded)."""
import math
import sys
from collections import Counter
from pathlib import Path

import pandas as pd
import pytest
from PyQt5.QtCore import QEvent, QItemSelectionModel, QModelIndex, Qt, QTimer
from PyQt5.QtGui import QKeyEvent
from PyQt5.QtWidgets import QAction, QDialog, QFileDialog, QMessageBox

from conftest import INPUT, ROOT, input_files, load_experiments


def select(panel, objects):
    """Select the tree rows holding the given samples / experiments."""
    selection = panel.tree_view.selectionModel()
    selection.clearSelection()

    def walk(parent):
        for row in range(panel.proxy_model.rowCount(parent)):
            index = panel.proxy_model.index(row, 0, parent)
            if panel.proxy_model.mapToSource(index).data(Qt.UserRole) in objects:
                selection.select(index, QItemSelectionModel.Select | QItemSelectionModel.Rows)
            walk(index)
    walk(QModelIndex())


def tree_experiments(panel):
    model = panel.model
    return [model.item(r).child(c, 0).data(Qt.UserRole)
            for r in range(model.rowCount()) for c in range(model.item(r).rowCount())]


@pytest.fixture
def loaded(main_window):
    """Main window with 3 HER and 2 CV files of sample #1 loaded."""
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_*.DTA')[:3] + input_files('CV_ECSA_#1_*.DTA')[:2])
    sample = next(iter(main_window.manager.samples.values()))
    return main_window, panel, sample


# ---------- application level

def test_openpyxl_is_installed():
    import openpyxl  # noqa: F401  (Excel export used by "Save!", "Save All Samples", "Save to Excel")


def test_unhandled_error_shows_dialog_and_app_keeps_running(main_window, qapp, monkeypatch):
    import main_app
    shown = []
    monkeypatch.setattr(QMessageBox, 'exec_', lambda self: shown.append(self.text()))
    monkeypatch.setattr(sys, 'excepthook', main_app.handle_uncaught_exception)
    QTimer.singleShot(0, lambda: 1 / 0)
    QTimer.singleShot(50, qapp.quit)
    qapp.exec_()
    assert len(shown) == 1 and 'ZeroDivisionError' in shown[0]


def test_no_duplicate_shortcuts(main_window):
    shortcuts = Counter(a.shortcut().toString() for a in main_window.findChildren(QAction) if a.shortcut().toString())
    assert [k for k, n in shortcuts.items() if n > 1] == []


# ---------- loading

def test_empty_files_are_reported_and_tree_has_one_row_per_sample(main_window, messages):
    empty = sorted(f for f in INPUT.glob('*.DTA') if f.stat().st_size == 0)
    if not empty:
        pytest.skip('no empty files in input/')
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_*.DTA')[:2] + input_files('CHRONOPOINTS_#1_*.DTA')[:2] + empty)

    assert len(main_window.manager.dict_of_experiments) == 4
    assert any(kind == 'warning' and 'pusty plik' in text for kind, _, text in messages)
    assert panel.model.rowCount() == len(main_window.manager.samples)


def test_folder_dialog_accepted_without_add_uses_highlighted_folder(qapp, monkeypatch):
    import gui.widgets.gui_functions as gf

    def accept_with_input_highlighted(dialog):
        dialog.setDirectory(str(ROOT))
        dialog.selectFile(str(INPUT))
        return QFileDialog.Accepted
    monkeypatch.setattr(gf.CustomMultiFolderDialog, 'exec_', accept_with_input_highlighted)
    files, accepted = gf.CustomMultiFolderDialog.get_folders(None)
    assert accepted and len(files) > 0


def test_folder_dialog_loads_only_files_with_the_text_in_the_name(qapp, monkeypatch, tmp_path):
    """The filter from the GitHub version ("QuasiRegex"): only .DTA files whose name contains the text."""
    import gui.widgets.gui_functions as gf
    for name in ('HER_#1.DTA', 'her_#2.DTA', 'CV_ECSA_#1.DTA', 'Sequence1.GSequence'):
        (tmp_path / name).write_text('')
    names = lambda files: sorted(f.name for f in files)
    assert names(gf.get_files_from_folder(tmp_path)) == ['CV_ECSA_#1.DTA', 'HER_#1.DTA', 'Sequence1.GSequence', 'her_#2.DTA']
    assert names(gf.get_files_from_folder(tmp_path, include='her')) == ['HER_#1.DTA', 'Sequence1.GSequence', 'her_#2.DTA']

    def accept_with_filter(dialog):
        dialog.folder_list.addItem(str(tmp_path))
        dialog.include_input.setText(' ECSA ')
        return QFileDialog.Accepted
    monkeypatch.setattr(gf.CustomMultiFolderDialog, 'exec_', accept_with_filter)
    files, accepted = gf.CustomMultiFolderDialog.get_folders(None)
    assert accepted and names(files) == ['CV_ECSA_#1.DTA', 'Sequence1.GSequence']


# ---------- plotting, deleting, exporting

def test_plot_with_sample_selected(loaded):
    window, panel, sample = loaded
    select(panel, [sample])
    window.handle_plotting()
    assert window.plot_manager.list_widget.count() == len(sample.experiments)


def test_delete_several_experiments(loaded):
    window, panel, sample = loaded
    two = sample.experiments[:2]
    select(panel, two)
    panel.delete_selected_items()
    assert not any(e in tree_experiments(panel) for e in two)
    assert not any(e.id in window.manager.dict_of_experiments or e in sample.experiments for e in two)


def test_hdf5_export_goes_to_chosen_path(loaded, tmp_path, monkeypatch):
    window, panel, sample = loaded
    project_file = ROOT / 'test.h5'
    mtime_before = project_file.stat().st_mtime if project_file.exists() else None
    target = tmp_path / 'export'
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(lambda *a, **k: (str(target), '')))
    for e in sample.experiments:
        e.process_data()

    select(panel, [sample])
    panel.save_both_to_hd5()

    with pd.HDFStore(str(tmp_path / 'export.h5'), 'r') as store:
        assert len(store.keys()) > 0
    assert (project_file.stat().st_mtime if project_file.exists() else None) == mtime_before


def test_hdf5_export_without_selection_does_not_crash(loaded, messages):
    _, panel, _ = loaded
    select(panel, [])
    panel.save_both_to_hd5()
    assert any(title == 'Zaznacz próbki' for _, title, _ in messages)


def test_pickle_restore_keeps_ids_unique(loaded, tmp_path, monkeypatch, qapp, messages, analyses):
    import main_app
    import gui.experiment_panel as experiment_panel
    window, panel, _ = loaded
    state = tmp_path / 'state'
    monkeypatch.setattr(experiment_panel, 'get_save_filename', lambda *a, **k: state)
    panel.save_to_pickle()

    second = main_app.MainWindow([])
    second_panel = second.experiment_panel
    monkeypatch.setattr(experiment_panel, 'get_file', lambda *a, **k: state.with_suffix('.pkl'))
    second_panel.restore_pickle(None)
    restored = set(second.manager.dict_of_experiments)

    second_panel.load_data(input_files('OCP*.DTA')[:1])
    assert restored <= set(second.manager.dict_of_experiments)
    assert len(second.manager.dict_of_experiments) == len(restored) + 1

    second_panel.restore_pickle(None)
    assert second_panel.model.rowCount() == len(second.manager.samples)


def test_origin_export_without_originpro_shows_message(qapp, messages, no_modal_dialogs):
    try:
        import originpro  # noqa: F401
        pytest.skip('originpro is installed: the export would really run')
    except ImportError:
        pass
    from gui.widgets.pandas_viewer import AnalysisViewer
    AnalysisViewer(pd.DataFrame({'a': [1]}), parent_name='x', df_name='y').export_to_origin()
    assert any(title == 'Origin niedostępny' for _, title, _ in messages)


# ---------- analysis windows

@pytest.fixture
def lsv_tree(loaded):
    window, _, _ = loaded
    lsv = window.manager.filter(object_type='LinearVoltammetry')
    for e in lsv:
        e.process_data()
    return window.manager, lsv


def test_overpotentials_reset(lsv_tree):
    from gui.analyses.overpotentials import OverpotentialsWindow
    manager, lsv = lsv_tree
    window = OverpotentialsWindow(manager.construct_tree(lsv), manager=manager)
    window.line_edit.setText('-10 -20')
    window.strip()
    window.reset()
    assert window.densities == [] and window.current_densities_layout.count() == 0


def test_overpotentials_geo_and_ecsa_with_missing_ecsa(lsv_tree, analyses):
    from gui.analyses.overpotentials import OverpotentialsWindow
    manager, lsv = lsv_tree
    lsv[0].apply_parameter('ecsa', 2.0)
    for e in lsv[:2]:
        e.set_area(0.196)
    window = OverpotentialsWindow(manager.construct_tree(lsv[:2]), manager=manager)
    window.selector.get_flat_list = lambda: lsv[:2]
    window.unit_combobox.setCurrentText('mA/cm²')
    window.line_edit.setText('-10 0')
    window.strip()
    window.line_edit.setText('-1')
    window.strip()
    window.densities[-1][1].setCurrentText('ECSA')

    window.calculate_overpotentials()

    table = analyses.get_all()[-1].get_data()['Overpotentials']
    assert table.shape == (2, 3)
    assert math.isnan(table.iloc[1, -1])          # experiment without ECSA
    assert table.iloc[:, 1].isna().all()          # current density 0 -> NaN, no crash


def test_escape_closes_tafel_window(lsv_tree, messages):
    from gui.analyses.tafel import TafelAnalysisWindow
    manager, lsv = lsv_tree
    window = TafelAnalysisWindow(manager.construct_tree(lsv), manager=manager)
    window.show()
    core = window.tafel_analyzer
    core.experiment_queue = [object()]
    core.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    assert window.result() == QDialog.Rejected and not window.isVisible()


def test_chronopoints(qapp, analyses):
    from core import ExperimentManager
    from gui.analyses.chronopoints import ChronopointsAnalysisWindow
    from gui.plots.plotting_area import ChronopointCanvas

    manager = ExperimentManager()
    chrono = load_experiments('CHRONOPOINTS_#1_#1*.DTA', process=False)[:2]
    for e in chrono:
        manager.add_experiment(e, e.folder)

    window = ChronopointsAnalysisWindow(manager.construct_tree(chrono), manager=manager)
    assert all(e.isProcessed for e in chrono)                     # the window processes chronoamperometry

    canvas = ChronopointCanvas()
    assert canvas.toolbar.canvas is canvas                        # toolbar attached to the canvas

    chrono[0].set_Ru(10.0)
    rows = []
    for e in chrono:
        x, y = e.get_xy_data(0)
        canvas.plot_chrono(x, y)
        canvas.set_Ru_and_potential_and_area(e.Ru, e.potential, e.geometrical_area)
        event = type('Event', (), {'inaxes': canvas.ax, 'xdata': float(x.iloc[len(x) // 2]),
                                   'ydata': float(y.iloc[len(y) // 2])})()
        canvas.on_click(event)
        rows.append(canvas.get_data())
    assert not math.isnan(rows[0][2]) and math.isnan(rows[1][2])   # no iR value carried over

    core = window.chronop_analyzer
    core.data = rows
    core.display_names_to_dataframe = [('', 's', 1, e.file_name) for e in chrono]
    core.create_analysis()
    table = analyses.get_all()[-1].get_data()['Chronopoints']
    assert list(table.columns) == ['T [s]', 'E vs RHE [V]', 'E_iR vs RHE [V]', 'J_GEO [A/cm2]']


def test_tafel_analysis_keeps_the_fitted_lines(lsv_tree, analyses, messages):
    """A sheet "Regression lines" (from the GitHub version): the two ends of each fitted line;
    the slopes and the fitted data are as before."""
    import numpy as np
    from scipy.stats import linregress
    from gui.analyses.tafel import TafelAnalysisWindow
    manager, lsv = lsv_tree
    window = TafelAnalysisWindow(manager.construct_tree(lsv), manager=manager)
    window.selector._move_all_to_right()
    core = window.tafel_analyzer
    core.start_analysis_queue()
    for _ in range(len(core.experiment_queue)):
        x = np.asarray(core.current_x, dtype=float); x = np.sort(x[np.isfinite(x)])
        core.canvas._on_span_select(float(x[int(len(x) * 0.55)]), float(x[int(len(x) * 0.75)]))
        core.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier))
    data = analyses.get_all()[-1].get_data()
    assert list(data) == ['Tafel Slopes', 'Raw Data', 'Regression lines']
    lines, fitted = data['Regression lines'], data['Raw Data']
    assert len(lines) == 2 and list(lines.columns) == list(fitted.columns)
    for start in range(0, fitted.shape[1], 2):                # each measurement: x and y columns
        xy = fitted.iloc[:, start:start + 2].dropna()
        fit = linregress(xy.iloc[:, 0], xy.iloc[:, 1])
        ends = lines.iloc[:, start:start + 2]
        assert ends.iloc[:, 0].tolist() == [xy.iloc[0, 0], xy.iloc[-1, 0]]
        assert np.allclose(ends.iloc[:, 1], fit.intercept + fit.slope * ends.iloc[:, 0])
        assert data['Tafel Slopes'].iloc[start // 2, 0] == pytest.approx(abs(fit.slope))
