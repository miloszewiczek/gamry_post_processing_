"""'Wszystkie próbki do Excela' and 'Zapisz do Excela…': ask where to save and before overwriting, readable headers."""
import shutil

import openpyxl
import pytest
from PyQt5.QtWidgets import QFileDialog, QMessageBox

from conftest import input_files
from gui import export_headers
from gui.excel_export import sample_file_names, sheet_name


@pytest.fixture
def new_format():
    previous = export_headers.old_format()
    export_headers.set_old_format(False)
    yield
    export_headers.set_old_format(previous)


@pytest.fixture
def two_samples(main_window, tmp_path):
    """Copies of two HER files in the folders Probka_A and Probka_B, loaded and processed."""
    files = []
    for sample, source in zip(('Probka_A', 'Probka_B'), input_files('HER_#1_#[12].DTA')):
        (tmp_path / 'dane' / sample).mkdir(parents=True)
        files.append(shutil.copy2(source, tmp_path / 'dane' / sample / source.name))
    panel = main_window.experiment_panel
    panel.load_data(files, show_report=False)
    for sample in panel.manager.samples.values():
        for e in sample.experiments:
            e.process_data()
    return panel


def choose_folder(monkeypatch, folder):
    asked = []
    def dialog(*args, **kwargs):
        asked.append(args)
        return str(folder)
    monkeypatch.setattr(QFileDialog, 'getExistingDirectory', staticmethod(dialog))
    return asked


def header(path):
    book = openpyxl.load_workbook(path, read_only=True)
    return [list(r) for r in book[book.sheetnames[0]].iter_rows(max_row=2, values_only=True)]


def test_all_samples_go_to_the_chosen_folder_with_readable_headers(two_samples, tmp_path, monkeypatch, messages, new_format):
    out = tmp_path / 'wyniki'
    out.mkdir()
    asked = choose_folder(monkeypatch, out)
    two_samples.save_all()
    assert asked, 'the folder was not asked for'
    assert sorted(p.name for p in out.iterdir()) == ['Probka_A.xlsx', 'Probka_B.xlsx']
    assert not list((tmp_path / 'dane').rglob('*.xlsx'))                    # nothing next to the measurements
    first, second = header(out / 'Probka_A.xlsx')
    assert first[0] == 'Probka_A – HER_#1_#1 – E vs RHE [V]'
    assert all(isinstance(v, float) for v in second)
    assert messages[-1][0] == 'information' and 'Zapisano plików Excel: 2' in messages[-1][2]


def test_existing_files_are_not_overwritten_without_asking(two_samples, tmp_path, monkeypatch, messages, new_format):
    out = tmp_path / 'wyniki'
    out.mkdir()
    (out / 'Probka_A.xlsx').write_text('mój plik')
    choose_folder(monkeypatch, out)
    asked = []
    def no(*args, **kwargs):
        asked.append(args[2])
        return QMessageBox.No
    monkeypatch.setattr(QMessageBox, 'question', staticmethod(no))
    two_samples.save_all()
    assert 'Probka_A.xlsx' in asked[0]
    assert (out / 'Probka_A.xlsx').read_text() == 'mój plik'                 # skipped
    assert (out / 'Probka_B.xlsx').exists()

    monkeypatch.setattr(QMessageBox, 'question', staticmethod(lambda *a, **k: QMessageBox.Cancel))
    (out / 'Probka_B.xlsx').unlink()
    two_samples.save_all()
    assert not (out / 'Probka_B.xlsx').exists()                              # cancel: nothing written


def test_cancelled_folder_writes_nothing(two_samples, tmp_path, monkeypatch, messages):
    monkeypatch.setattr(QFileDialog, 'getExistingDirectory', staticmethod(lambda *a, **k: ''))
    assert two_samples.save_all() is None
    assert not list(tmp_path.rglob('*.xlsx'))


def test_selected_measurements_go_to_the_chosen_file(two_samples, tmp_path, monkeypatch, messages, new_format):
    experiments = [e for s in two_samples.manager.samples.values() for e in s.experiments]
    target = tmp_path / 'wybrane'                                           # without .xlsx: it is added
    suggested = []
    def dialog(*args, **kwargs):
        suggested.append(args[2])
        return str(target), ''
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(dialog))
    two_samples.quick_save_logic(experiments)
    assert suggested[0].endswith('Zaznaczone_pomiary.xlsx')
    first, _ = header(tmp_path / 'wybrane.xlsx')
    assert 'Probka_A – HER_#1_#1 – E vs RHE [V]' in first and 'Probka_B – HER_#1_#2 – E vs RHE [V]' in first

    monkeypatch.setattr(QMessageBox, 'question', staticmethod(lambda *a, **k: QMessageBox.No))
    before = (tmp_path / 'wybrane.xlsx').read_bytes()
    assert two_samples.quick_save_logic(experiments[:1]) is None             # the name with .xlsx exists: asked
    assert (tmp_path / 'wybrane.xlsx').read_bytes() == before


def test_old_format_keeps_the_old_headers(two_samples, tmp_path, monkeypatch, messages):
    export_headers.set_old_format(True)
    try:
        choose_folder(monkeypatch, tmp_path)
        two_samples.save_all()
        first, _ = header(tmp_path / 'Probka_A.xlsx')
        assert first[0] == 'Path' and first[1].endswith('HER_#1_#1.DTA')
    finally:
        export_headers.set_old_format(False)


def test_names_of_files_and_sheets():
    class S:
        def __init__(self, name):
            self.sample_name = name
    a, b, c = S('Probka'), S('probka'), S('Inna')
    assert list(sample_file_names([a, b, c]).values()) == ['Probka.xlsx', 'probka_2.xlsx', 'Inna.xlsx']
    assert sheet_name(('Ni/Fe', 'Cycle 1')) == 'Ni_Fe_Cycle 1'
    assert sheet_name(('x' * 40,)) == 'x' * 31
