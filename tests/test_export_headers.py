"""Excel headers: one row "Próbka – plik – wielkość [jednostka]", the numbers as before, old format optional."""
import numpy as np
import openpyxl
import pandas as pd
import pytest
from PyQt5.QtWidgets import QFileDialog

from conftest import input_files
from gui import export_headers
from gui.export_headers import Labels, flat_table, quantity


@pytest.fixture
def new_format():
    previous = export_headers.old_format()
    export_headers.set_old_format(False)
    yield
    export_headers.set_old_format(previous)


class FakeSample:
    def __init__(self, name, tag, files):
        self.sample_name, self.user_tag = name, tag
        self.experiments = [type('Exp', (), {'file_path': f, 'id': i})() for i, f in enumerate(files)]


def test_columns_of_a_sample_name_the_sample_the_file_and_the_quantity():
    columns = pd.MultiIndex.from_tuples(
        [('/dane/Probka_A/HER_#1_#1.DTA', 'E vs RHE [V]'), ('/dane/Probka_A/HER_#1_#1.DTA', 'J_GEO [A/cm2]'),
         ('/dane/Probka_B/HER_#1_#3.DTA', 'E vs RHE [V]')], names=['Path', 'Parameter'])
    df = pd.DataFrame(np.arange(6.0).reshape(2, 3), columns=columns)
    labels = Labels([FakeSample('Probka_A', '', ['/dane/Probka_A/HER_#1_#1.DTA']),
                     FakeSample('Probka_B', 'NiFe', ['/dane/Probka_B/HER_#1_#3.DTA'])])
    flat = flat_table(df, labels)
    assert list(flat.columns) == ['Probka_A – HER_#1_#1 – E vs RHE [V]', 'Probka_A – HER_#1_#1 – J_GEO [A/cm²]',
                                  'NiFe – HER_#1_#3 – E vs RHE [V]']             # the tag instead of the sample
    assert np.array_equal(flat.to_numpy(), df.to_numpy())                         # the numbers as they were
    assert list(flat.index) == [0, 1]


def test_rows_of_an_analysis_become_columns_with_units():
    index = pd.MultiIndex.from_tuples([('', 'Probka_A', 'Cycle 1', 'HER_#1_#1.DTA'),
                                       ('NiFe', 'Probka_B', 'Cycle 1', 'HER_#1_#3.DTA')],
                                      names=['Tag', 'Sample', 'Cycle', 'Experiment'])
    df = pd.DataFrame({'-0.01GEO': [0.31, 0.29], '-0.001ECSA': [0.2, np.nan]}, index=index)
    flat = flat_table(df)
    assert list(flat.columns) == ['Measurement', 'Cycle', 'η at J_GEO = -0.01 A/cm² [V]',
                                  'η at J_ECSA = -0.001 A/cm² [V]']
    assert list(flat['Measurement']) == ['Probka_A – HER_#1_#1', 'NiFe – HER_#1_#3']
    assert np.array_equal(flat.iloc[:, 2:].to_numpy(), df.to_numpy(), equal_nan=True)


@pytest.mark.parametrize('name, expected', [('Slope', 'Slope [F]'), ('R^2', 'R² [-]'), ('I [A]', 'I [A]'),
                                            ('J_GEO [A/cm2]', 'J_GEO [A/cm²]'), ('Tafel slope [V/dec]', 'Tafel slope [V/dec]')])
def test_every_quantity_has_a_unit(name, expected):
    assert quantity(name) == expected


def test_a_numbered_index_is_not_written():
    df = pd.DataFrame({'T [s]': [0.5, 1.0]}, index=pd.Index([0, 1], name='Pt'))
    assert list(flat_table(df).columns) == ['T [s]']


def labplot_file(window, tmp_path, monkeypatch):
    panel = window.experiment_panel
    panel.load_data(input_files('HER_#1_#[12].DTA'))
    for sample in panel.manager.samples.values():
        for e in sample.experiments:
            e.process_data()
    path = tmp_path / 'labplot.xlsx'
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(lambda *a, **k: (str(path), '')))
    panel.save_summary_to_excel()
    return openpyxl.load_workbook(path, read_only=True)


def test_labplot_export_has_one_header_row_without_paths(main_window, tmp_path, monkeypatch, new_format):
    book = labplot_file(main_window, tmp_path, monkeypatch)
    sheet = book[[n for n in book.sheetnames if n.startswith('HER')][0]]
    rows = list(sheet.iter_rows(max_row=2, values_only=True))
    assert rows[0][:2] == ('input – HER_#1_#1 – E vs RHE [V]', 'input – HER_#1_#1 – I [A]')
    assert all(isinstance(v, float) for v in rows[1])                            # data from the second row
    assert not any('/' in h for h in rows[0] if '[' not in h)


def test_old_header_format_can_be_switched_on(main_window, tmp_path, monkeypatch, new_format):
    action = main_window.experiment_panel.action_old_headers
    assert action in main_window.menus['E&ksport'].actions() and not action.isChecked()
    action.setChecked(True)
    try:
        book = labplot_file(main_window, tmp_path, monkeypatch)
        sheet = book[[n for n in book.sheetnames if n.startswith('HER')][0]]
        header = next(sheet.iter_rows(max_row=1, values_only=True))
        assert header[0].endswith('HER_#1_#1.DTA_E vs RHE [V]') and str(input_files('HER_#1_#1.DTA')[0].parent) in header[0]
    finally:
        action.setChecked(False)
    assert not export_headers.old_format()
