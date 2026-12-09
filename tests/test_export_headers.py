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
    previous = export_headers.header_style()
    export_headers.set_header_style(export_headers.ONE_ROW)          # these tests check the one-row headers
    yield
    export_headers.set_header_style(previous)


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


def test_header_style_is_chosen_in_the_menu(main_window, tmp_path, monkeypatch):
    panel = main_window.experiment_panel
    previous = export_headers.header_style()
    actions = [panel.action_headers_two_rows, panel.action_headers_one_row, panel.action_old_headers]
    assert all(a in main_window.menus['E&ksport'].actions() for a in actions)
    try:
        panel.action_old_headers.setChecked(True)
        assert export_headers.old_format() and not panel.action_headers_two_rows.isChecked()
        book = labplot_file(main_window, tmp_path, monkeypatch)
        sheet = book[[n for n in book.sheetnames if n.startswith('HER')][0]]
        header = next(sheet.iter_rows(max_row=1, values_only=True))
        assert header[0].endswith('HER_#1_#1.DTA_E vs RHE [V]') and str(input_files('HER_#1_#1.DTA')[0].parent) in header[0]
        panel.action_headers_one_row.setChecked(True)
        assert export_headers.header_style() == export_headers.ONE_ROW and not panel.action_old_headers.isChecked()
    finally:
        export_headers.set_header_style(previous)


def test_two_header_rows_are_the_default(main_window, tmp_path, monkeypatch):
    from PyQt5.QtCore import QSettings
    settings = QSettings()
    saved = {k: settings.value(k) for k in (export_headers.STYLE_KEY, export_headers.OLD_FORMAT_KEY)}
    try:
        settings.remove(export_headers.STYLE_KEY)
        settings.remove(export_headers.OLD_FORMAT_KEY)
        assert export_headers.header_style() == export_headers.TWO_ROWS
        settings.setValue(export_headers.OLD_FORMAT_KEY, True)                # the former on/off setting
        assert export_headers.header_style() == export_headers.OLD
        export_headers.set_old_format(False)
        assert export_headers.header_style() == export_headers.TWO_ROWS
        path = tmp_path / 'labplot.xlsx'
        labplot_file(main_window, tmp_path, monkeypatch).close()
        book = openpyxl.load_workbook(path)                                   # not read-only: merged cells
        sheet = book[[n for n in book.sheetnames if n.startswith('HER')][0]]
        rows = list(sheet.iter_rows(max_row=3, values_only=True))
        assert rows[0][:4] == ('input – HER_#1_#1', None, None, 'input – HER_#1_#2')
        assert rows[1][:3] == ('E vs RHE [V]', 'I [A]', 'J_GEO [A/cm²]')
        assert all(isinstance(v, float) for v in rows[2])
        assert 'A1:C1' in [str(r) for r in sheet.merged_cells.ranges] and sheet.freeze_panes == 'A3'
    finally:
        for key, value in saved.items():
            settings.remove(key) if value is None else settings.setValue(key, value)


@pytest.mark.parametrize('engine', ['openpyxl', 'xlsxwriter'])
def test_two_rows_with_both_excel_writers(tmp_path, engine):
    from gui.export_headers import readable_table, write_table, TWO_ROWS
    columns = pd.MultiIndex.from_tuples([('/d/A/HER_#1_#1.DTA', 'E vs RHE [V]'), ('/d/A/HER_#1_#1.DTA', 'I [A]'),
                                         ('/d/A/HER_#1_#2.DTA', 'E vs RHE [V]')], names=['Path', 'Parameter'])
    df = pd.DataFrame([[0.1, -1e-5, 0.2], [0.3, np.nan, 0.4]], columns=columns)
    table, pairs = readable_table(df, Labels([FakeSample('A', '', ['/d/A/HER_#1_#1.DTA', '/d/A/HER_#1_#2.DTA'])]))
    path = tmp_path / f'{engine}.xlsx'
    with pd.ExcelWriter(path, engine=engine) as writer:
        write_table(writer, table, pairs, 'Dane', TWO_ROWS)
    sheet = openpyxl.load_workbook(path)['Dane']
    rows = list(sheet.iter_rows(values_only=True))
    assert rows[0] == ('A – HER_#1_#1', None, 'A – HER_#1_#2')
    assert rows[1] == ('E vs RHE [V]', 'I [A]', 'E vs RHE [V]')
    assert rows[2:] == [(0.1, -1e-5, 0.2), (0.3, None, 0.4)]                   # the numbers as they were
    assert [str(r) for r in sheet.merged_cells.ranges] == ['A1:B1']


def test_two_rows_in_a_text_file(tmp_path):
    from gui.export_headers import write_csv, TWO_ROWS
    table = pd.DataFrame({0: [0.1], 1: [-1e-5]})
    write_csv(tmp_path / 'xy.csv', table, [('A – HER_#1_#1', 'E vs RHE [V]'), ('A – HER_#1_#1', 'I [A]')], TWO_ROWS)
    lines = (tmp_path / 'xy.csv').read_text(encoding='utf-8').splitlines()
    assert lines[:2] == ['A – HER_#1_#1\tA – HER_#1_#1', 'E vs RHE [V]\tI [A]']
    assert lines[2].split('\t') == ['0.1', '-1e-05']
