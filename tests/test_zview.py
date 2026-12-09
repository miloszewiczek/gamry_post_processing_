"""EIS files to ZView (.z60): from the GitHub version, with the location asked and no silent overwrite."""
from pathlib import Path

import gamry_parser
import pytest
from PyQt5.QtWidgets import QFileDialog, QMessageBox

from conftest import INPUT, input_files
from core.functions.zview import HEADER_LINES, convert_to_zview

EIS_FILE = INPUT / 'EIS_POTENTIAL_#1_#1.DTA'


def test_file_has_the_zview_header_and_the_eis_data(tmp_path):
    written, skipped = convert_to_zview([EIS_FILE], tmp_path)
    assert skipped == {} and [p.name for p in written] == ['EIS_POTENTIAL_#1_#1.z60']
    lines = written[0].read_text(encoding='utf-8').split('\n')
    assert lines[:8] == HEADER_LINES
    assert lines[8] == 'Freq(Hz),DCcurr(A),DCpot(V),Time(S),Zprime(Ohm),Zbis(Ohm),GD,X,Y'
    parser = gamry_parser.GamryParser(); parser.load(str(EIS_FILE))
    curve = parser.curves[0]
    rows = [line.split(',') for line in lines[9:] if line]
    assert len(rows) == len(curve)
    assert float(rows[0][0]) == pytest.approx(curve['Freq'].iloc[0])
    assert float(rows[-1][4]) == pytest.approx(curve['Zreal'].iloc[-1])
    assert float(rows[-1][5]) == pytest.approx(curve['Zimag'].iloc[-1])
    assert not list(tmp_path.glob('*.tmp'))                     # written through a temporary file


def test_other_and_unreadable_files_are_skipped_not_given_other_data(tmp_path):
    """In the GitHub version a file that could not be read got the previous file's data."""
    broken = tmp_path / 'zepsuty.DTA'
    broken.write_text('to nie jest plik Gamry')
    target = tmp_path / 'wyniki'; target.mkdir()
    written, skipped = convert_to_zview([EIS_FILE, broken, INPUT / 'HER_#1_#1.DTA'], target)
    assert [p.name for p in written] == ['EIS_POTENTIAL_#1_#1.z60']
    assert set(p.name for p in skipped) == {'zepsuty.DTA', 'HER_#1_#1.DTA'}
    assert 'nie jest pomiar EIS' in skipped[INPUT / 'HER_#1_#1.DTA']
    assert sorted(p.name for p in target.iterdir()) == ['EIS_POTENTIAL_#1_#1.z60']


@pytest.mark.skipif(not list((INPUT / 'eis_inp').glob('*.z60')), reason='local .z60 files from the GitHub version')
def test_same_files_as_the_github_version(tmp_path):
    for z60 in (INPUT / 'eis_inp').glob('*.z60'):
        written, _ = convert_to_zview([z60.with_suffix('.DTA')], tmp_path)
        assert written[0].read_bytes() == z60.read_bytes(), z60.name


# ---- the menu entry: Eksport → Pliki EIS do ZView (.z60)… -------------------------------------
@pytest.fixture
def eis_window(main_window, monkeypatch, tmp_path):
    panel = main_window.experiment_panel
    panel.load_data(input_files('EIS_POTENTIAL_#1_#[12].DTA'))
    panel.select_all_experiments_globally()
    monkeypatch.setattr(QFileDialog, 'getExistingDirectory', staticmethod(lambda *a, **k: str(tmp_path)))
    return panel


def answer(monkeypatch, button):
    asked = []
    monkeypatch.setattr(QMessageBox, 'question', staticmethod(lambda *a, **k: asked.append(a) or button))
    return asked


def test_menu_entry_writes_the_selected_eis_measurements(eis_window, tmp_path, monkeypatch, messages):
    asked = answer(monkeypatch, QMessageBox.Yes)
    assert eis_window.action_export_to_zview in [a for a in eis_window.menu_layout()[4][1]]
    eis_window.action_export_to_zview.trigger()
    assert sorted(p.name for p in tmp_path.glob('*.z60')) == ['EIS_POTENTIAL_#1_#1.z60', 'EIS_POTENTIAL_#1_#2.z60']
    assert asked == []                                          # nothing to overwrite: no question
    assert any(title == 'Eksport do ZView' and 'Zapisano plików .z60: 2' in text for _, title, text in messages)


@pytest.mark.parametrize('button, overwritten', [(QMessageBox.Yes, True), (QMessageBox.No, False),
                                                 (QMessageBox.Cancel, False)])
def test_asks_before_overwriting(eis_window, tmp_path, monkeypatch, messages, button, overwritten):
    old = tmp_path / 'EIS_POTENTIAL_#1_#1.z60'
    old.write_text('stary plik')
    asked = answer(monkeypatch, button)
    eis_window.export_to_zview()
    assert len(asked) == 1
    assert (old.read_text(encoding='utf-8') != 'stary plik') == overwritten
    other = tmp_path / 'EIS_POTENTIAL_#1_#2.z60'
    assert other.exists() == (button != QMessageBox.Cancel)     # Cancel: nothing is written


def test_without_eis_selected_it_asks_for_folders(main_window, monkeypatch, tmp_path, messages):
    import gui.widgets.gui_functions as gf
    monkeypatch.setattr(gf.CustomMultiFolderDialog, 'get_folders',
                        staticmethod(lambda *a, **k: ([EIS_FILE, INPUT / 'HER_#1_#1.DTA'], True)))
    monkeypatch.setattr(QFileDialog, 'getExistingDirectory', staticmethod(lambda *a, **k: str(tmp_path)))
    written, skipped = main_window.experiment_panel.export_to_zview()
    assert [p.name for p in written] == ['EIS_POTENTIAL_#1_#1.z60'] and list(skipped) == [INPUT / 'HER_#1_#1.DTA']
