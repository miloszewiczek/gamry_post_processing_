"""Common "Zapisz wykres…" and the remembered save folder (gui/save_plot.py)."""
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
    from gui import save_plot
    chosen = {}

    def fake_exec(dialog):
        for name, value in chosen.items():
            if name == 'format':
                dialog.format.setCurrentIndex(dialog.format.findData(value))
            elif name == 'size':
                dialog.size.setCurrentText(value)
            else:
                getattr(dialog, name).setValue(value)
        dialog.accept()
        return QDialog.Accepted
    monkeypatch.setattr(save_plot.SavePlotDialog, 'exec', fake_exec)
    return chosen


def test_folder_is_remembered_and_the_name_proposed(qapp, file_dialog, tmp_path):
    from gui.save_plot import ask_save_path
    file_dialog['answer'] = str(tmp_path / 'wynik.xlsx')
    assert ask_save_path(None, 'T', 'Wyniki.xlsx', 'Pliki Excel (*.xlsx)') == str(tmp_path / 'wynik.xlsx')
    ask_save_path(None, 'T', 'CDL_Próbka A.png', 'Obraz PNG (*.png)')
    assert file_dialog['starts'][1] == os.path.join(str(tmp_path), 'CDL_Próbka A.png')


def test_cancel_saves_nothing_and_keeps_the_folder(qapp, file_dialog, tmp_path):
    from gui.save_plot import ask_save_path, last_folder, remember_folder
    remember_folder(str(tmp_path / 'x.png'))
    file_dialog['answer'] = ''
    assert ask_save_path(None, 'T', 'a.png', 'Obraz PNG (*.png)') is None
    assert last_folder() == str(tmp_path)


def test_extension_added_and_overwrite_confirmed(qapp, file_dialog, tmp_path, monkeypatch):
    from gui.save_plot import ask_save_path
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
    from gui.plotting_area import ChronopointCanvas
    from gui.save_plot import save_figure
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
    from gui.plotting_area import TafelCanvas
    from gui.save_plot import save_figure
    canvas = TafelCanvas()
    accept_options.update(format=extension)
    file_dialog['answer'] = str(tmp_path / f'tafel.{extension}')
    save_figure(None, canvas)
    assert (tmp_path / f'tafel.{extension}').read_bytes().startswith(start)
    assert '*.' + extension in file_dialog['filters'][0]


def test_cdl_saved_side_by_side_and_screen_layout_restored(qapp, file_dialog, accept_options, tmp_path, messages):
    from core import ExperimentManager
    from gui.double_layer import DoubleLayerDialog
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
    assert messages and messages[-1][1] == 'Zapisano wykres'
    window.close()


def test_toolbar_button_uses_the_common_save(qapp, file_dialog, accept_options, tmp_path):
    from gui.plotting_area import TafelCanvas
    canvas = TafelCanvas()
    canvas.save_name = 'Tafel_próbka_HER_#1_#1'
    accept_options.update(format='png', size='Jak na ekranie')
    file_dialog['answer'] = str(tmp_path / 't.png')
    canvas.toolbar.save_figure()
    assert (tmp_path / 't.png').exists()
    assert file_dialog['starts'][0].endswith('Tafel_próbka_HER_#1_#1.png')


def test_safe_file_name():
    from gui.save_plot import safe_file_name, suggested_name
    assert safe_file_name('a/b:c?') == 'a_b_c'
    assert suggested_name('CDL', 'Próbka A', '') == 'CDL_Próbka A'
