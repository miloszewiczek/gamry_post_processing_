"""Common "Zapisz wykres…" and the remembered save folder (gui/plots/save_plot.py)."""
import os

import pytest
from PyQt5.QtWidgets import QDialog, QFileDialog, QMessageBox

from conftest import load_experiments


@pytest.fixture
def file_dialog(monkeypatch):
    """Answers the file dialog with calls['answer'] and records where it started."""
    calls = {'answer': '', 'starts': [], 'filters': []}

    def fake(parent, title, start, filters, *args, **kwargs):
        calls['starts'].append(start)
        calls['filters'].append(filters)
        return calls['answer'], filters.split(';;')[0]
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(fake))
    return calls


@pytest.fixture
def accept_options(monkeypatch):
    """The format and size dialog is accepted with what is set in it."""
    from gui.plots import save_plot
    chosen = {}

    def fake_exec(dialog):
        for name, value in chosen.items():
            if name == 'format':
                dialog.format.setCurrentIndex(dialog.format.findData(value))
            elif name == 'size':
                dialog.size.setCurrentText(value)
            elif name == 'trim':
                dialog.trim.setChecked(value)
            else:
                getattr(dialog, name).setValue(value)
        dialog.accept()
        return QDialog.Accepted
    monkeypatch.setattr(save_plot.SavePlotDialog, 'exec', fake_exec)
    return chosen


def test_folder_is_remembered_and_the_name_proposed(qapp, file_dialog, tmp_path):
    from gui.plots.save_plot import ask_save_path
    file_dialog['answer'] = str(tmp_path / 'wynik.xlsx')
    assert ask_save_path(None, 'T', 'Wyniki.xlsx', 'Pliki Excel (*.xlsx)') == str(tmp_path / 'wynik.xlsx')
    ask_save_path(None, 'T', 'CDL_Próbka A.png', 'Obraz PNG (*.png)')
    assert file_dialog['starts'][1] == os.path.join(str(tmp_path), 'CDL_Próbka A.png')


def test_cancel_saves_nothing_and_keeps_the_folder(qapp, file_dialog, tmp_path):
    from gui.plots.save_plot import ask_save_path, last_folder, remember_folder
    remember_folder(str(tmp_path / 'x.png'))
    file_dialog['answer'] = ''
    assert ask_save_path(None, 'T', 'a.png', 'Obraz PNG (*.png)') is None
    assert last_folder() == str(tmp_path)


def test_extension_added_and_overwrite_confirmed(qapp, file_dialog, tmp_path, monkeypatch):
    from gui.plots.save_plot import ask_save_path
    (tmp_path / 'wykres.png').write_bytes(b'old')
    file_dialog['answer'] = str(tmp_path / 'wykres')            # typed without the extension
    answers = []
    monkeypatch.setattr(QMessageBox, 'question', staticmethod(lambda *a, **k: answers.pop(0)))
    answers.append(QMessageBox.No)
    assert ask_save_path(None, 'T', 'wykres.png', 'Obraz PNG (*.png)') is None
    answers.append(QMessageBox.Yes)
    assert ask_save_path(None, 'T', 'wykres.png', 'Obraz PNG (*.png)') == str(tmp_path / 'wykres.png')


def test_size_in_cm_is_exact_and_the_screen_is_kept(qapp, file_dialog, accept_options, tmp_path):
    from matplotlib.image import imread
    from gui.plots.plotting_area import ChronopointCanvas
    from gui.plots.save_plot import save_figure
    exp = load_experiments('CHRONOPOINTS_#1_#1.DTA')[0]
    canvas = ChronopointCanvas()
    canvas.plot_chrono(*exp.get_xy_data(0), exp)
    before = tuple(canvas.figure.get_size_inches())
    accept_options.update(format='png', size='Własny (cm)', width_cm=8.0, height_cm=6.0, dpi=300)
    file_dialog['answer'] = str(tmp_path / 'chrono.png')
    assert save_figure(None, canvas) == str(tmp_path / 'chrono.png')
    height, width = imread(str(tmp_path / 'chrono.png')).shape[:2]
    # 8 × 6 cm at 300 DPI (matplotlib drops the fraction of a pixel)
    assert abs(width - 8 / 2.54 * 300) < 1 and abs(height - 6 / 2.54 * 300) < 1
    assert tuple(canvas.figure.get_size_inches()) == before


@pytest.mark.parametrize('extension, start', [('pdf', b'%PDF'), ('svg', b'<?xml')])
def test_vector_formats(qapp, file_dialog, accept_options, tmp_path, extension, start):
    from gui.plots.plotting_area import TafelCanvas
    from gui.plots.save_plot import save_figure
    canvas = TafelCanvas()
    accept_options.update(format=extension)
    file_dialog['answer'] = str(tmp_path / f'tafel.{extension}')
    save_figure(None, canvas)
    assert (tmp_path / f'tafel.{extension}').read_bytes().startswith(start)
    assert '*.' + extension in file_dialog['filters'][0]


def test_cdl_saved_side_by_side_and_screen_layout_restored(qapp, file_dialog, accept_options, tmp_path, messages):
    from core import ExperimentManager
    from gui.analyses.double_layer import DoubleLayerDialog
    cv = load_experiments('CV_ECSA_#1_*.DTA')
    manager = ExperimentManager()
    for e in cv:
        manager.add_experiment(e, e.folder)
    window = DoubleLayerDialog(manager.construct_tree(cv), manager=manager)
    window.resize(1400, 800)
    window.show()
    qapp.processEvents()
    window.selector._move_all_to_right()
    widget = window.analysis_widget
    widget.run_cdl_calculation()
    canvas = widget.canvas
    assert canvas.stacked                                       # narrow on the screen
    arrangement = []
    original = canvas.figure.savefig
    canvas.figure.savefig = lambda *a, **k: (arrangement.append(canvas.stacked), original(*a, **k))
    accept_options.update(format='png', size='Własny (cm)', width_cm=16.0, height_cm=7.0)
    file_dialog['answer'] = str(tmp_path / 'cdl.png')
    widget.save_figure_for_word()
    assert arrangement == [False]                               # side by side in the wide file
    assert canvas.stacked and (tmp_path / 'cdl.png').exists()   # the screen is as before
    assert file_dialog['starts'][0].endswith('CDL_input.png')
    # no window to click away: a light-blue bar on the plot says where the file is
    assert not any(title == 'Zapisano wykres' for _, title, _ in messages)
    assert 'cdl.png' in canvas._saved_notice.text() and not canvas._saved_notice.isHidden()
    window.close()


def test_toolbar_button_uses_the_common_save(qapp, file_dialog, accept_options, tmp_path):
    from gui.plots.plotting_area import TafelCanvas
    canvas = TafelCanvas()
    canvas.save_name = 'Tafel_próbka_HER_#1_#1'
    accept_options.update(format='png', size='Jak na ekranie')
    file_dialog['answer'] = str(tmp_path / 't.png')
    canvas.toolbar.save_figure()
    assert (tmp_path / 't.png').exists()
    assert file_dialog['starts'][0].endswith('Tafel_próbka_HER_#1_#1.png')


def test_safe_file_name():
    from gui.plots.save_plot import safe_file_name, suggested_name
    assert safe_file_name('a/b:c?') == 'a_b_c'
    assert suggested_name('CDL', 'Próbka A', '') == 'CDL_Próbka A'


def test_every_plot_toolbar_uses_the_common_save(qapp):
    """The main plot, the analysis windows, Mini Origin and the EIS point selection: one save."""
    from gui.plots.plotting_area import AnalysisPlotToolbar, PlotToolbar, PlottingArea, PlottingCanvas, TafelCanvas
    toolbars = [PlottingArea().toolbar, TafelCanvas().toolbar, PlottingCanvas(toolbar=True).toolbar]
    assert isinstance(toolbars[-1], AnalysisPlotToolbar)        # EIS point selection: Polish, with margins
    for toolbar in toolbars:
        assert isinstance(toolbar, PlotToolbar)
        assert type(toolbar).save_figure is PlotToolbar.save_figure


def test_main_plot_diskette(qapp, file_dialog, accept_options, tmp_path):
    from gui.plots.plotting_area import PlottingArea
    area = PlottingArea()
    accept_options.update(format='pdf')
    file_dialog['answer'] = str(tmp_path / 'glowny.pdf')
    area.toolbar.save_figure()
    assert (tmp_path / 'glowny.pdf').read_bytes().startswith(b'%PDF')
    assert file_dialog['starts'][0].endswith('Wykres.pdf')
    assert not area.Canvas._saved_notice.isHidden()


def test_ocp_plot_context_menu_uses_the_common_save(qapp, file_dialog, accept_options, tmp_path, monkeypatch):
    from PyQt5.QtCore import QPoint
    from PyQt5.QtGui import QContextMenuEvent
    from PyQt5.QtWidgets import QLabel, QMenu
    from gui.plots.plotting_area import OCPPlot
    plot = OCPPlot((5, 5), 100, QLabel())
    monkeypatch.setattr(QMenu, 'exec_', lambda menu, *a: next(a for a in menu.actions() if a.text() == 'Zapisz wykres…'))
    accept_options.update(format='png', size='Jak na ekranie')
    file_dialog['answer'] = str(tmp_path / 'ocp.png')
    plot.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Mouse, QPoint(5, 5), QPoint(5, 5)))
    assert (tmp_path / 'ocp.png').exists()
    assert file_dialog['starts'][0].endswith('OCP.png')


def test_trim_white_margins(qapp, file_dialog, accept_options, tmp_path):
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
    from matplotlib.figure import Figure
    from matplotlib.image import imread
    from gui.plots.save_plot import save_figure
    sizes = {}
    for trim in (False, True):
        canvas = FigureCanvasQTAgg(Figure())
        canvas.figure.add_axes([0.3, 0.3, 0.4, 0.4]).plot([0, 1], [0, 1])     # a wide white border
        accept_options.clear()
        accept_options.update(format='png', size='Własny (cm)', width_cm=10.0, height_cm=8.0, dpi=100)
        accept_options['trim'] = trim
        file_dialog['answer'] = str(tmp_path / f'{trim}.png')
        save_figure(None, canvas)
        sizes[trim] = imread(str(tmp_path / f'{trim}.png')).shape[:2]
    assert abs(sizes[False][0] - 315) <= 1 and sizes[False][1] == 393     # 8 × 10 cm at 100 DPI
    assert sizes[True][0] < 0.8 * sizes[False][0] and sizes[True][1] < 0.8 * sizes[False][1]


def test_trim_is_off_by_default_outside_mini_origin(qapp):
    from gui.plots.save_plot import SavePlotDialog
    assert not SavePlotDialog().trim.isChecked()


@pytest.mark.parametrize('extension, start', [('tif', (b'II*\x00', b'MM\x00*')), ('eps', (b'%!PS',)),
                                              ('jpg', (b'\xff\xd8',))])
def test_more_formats(qapp, file_dialog, accept_options, tmp_path, extension, start):
    from gui.plots.plotting_area import TafelCanvas
    from gui.plots.save_plot import save_figure
    accept_options.update(format=extension)
    file_dialog['answer'] = str(tmp_path / f'wykres.{extension}')
    save_figure(None, TafelCanvas())
    assert (tmp_path / f'wykres.{extension}').read_bytes().startswith(start)


def test_mini_origin_button_and_diskette_save_1_to_1_with_trimmed_margins(qapp, file_dialog, tmp_path, monkeypatch):
    """Mini Origin starts the dialog with the size from its panel and "Przytnij białe marginesy";
    the file is the plot drawn anew at that size, as the former "w skali 1:1 dla Worda" button did."""
    import numpy as np
    from matplotlib.figure import Figure
    from matplotlib.image import imread
    from PyQt5.QtCore import QSettings
    from gui.plots import save_plot
    from gui.analyses.mini_origin import MiniOriginDialog
    seen = []

    def fake_exec(dialog):
        seen.append((dialog.size.currentText(), dialog.width_cm.value(), dialog.height_cm.value(),
                     dialog.trim.isChecked()))
        dialog.format.setCurrentIndex(dialog.format.findData('png'))
        dialog.dpi.setValue(300)
        dialog.accept()
        return QDialog.Accepted
    monkeypatch.setattr(save_plot.SavePlotDialog, 'exec', fake_exec)
    remembered = [QSettings().value(f'save_plot/{key}') for key in ('size', 'width_cm', 'height_cm')]
    mini = MiniOriginDialog(load_experiments('HER_#1_*.DTA')[:2])
    mini.spn_width_cm.setValue(8.5)
    mini.spn_height_cm.setValue(6.0)
    file_dialog['answer'] = str(tmp_path / 'przycisk.png')
    mini.zapisz_obrazek()
    file_dialog['answer'] = str(tmp_path / 'dyskietka.png')
    mini.toolbar.save_figure()
    assert seen == [('Własny (cm)', 8.5, 6.0, True)] * 2
    # the former method: the plot drawn anew at 8.5 × 6 cm, 300 DPI, white margins cut
    reference = Figure(figsize=(8.5 / 2.54, 6.0 / 2.54), dpi=300, facecolor='white')
    mini._rysuj_zawartosc_na_figurze(reference)
    reference.savefig(str(tmp_path / 'dawniej.png'), dpi=300, bbox_inches='tight', facecolor='white')
    old = imread(str(tmp_path / 'dawniej.png'))
    for name in ('przycisk.png', 'dyskietka.png'):
        assert np.array_equal(imread(str(tmp_path / name)), old)
    # Mini Origin's size is not remembered for the other windows
    assert [QSettings().value(f'save_plot/{key}') for key in ('size', 'width_cm', 'height_cm')] == remembered
