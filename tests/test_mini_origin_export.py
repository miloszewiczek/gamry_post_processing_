"""Mini Origin → "Eksportuj X i Y": one header row "Próbka – plik – wielkość [jednostka]", the numbers as before."""
import numpy as np
import openpyxl
import pandas as pd
import pytest

from conftest import load_experiments
from gui import export_headers
from gui.export_headers import scaled_quantity


@pytest.fixture
def mini(qapp, monkeypatch, tmp_path, messages):
    """Mini Origin with two HER curves of the sample 'input' (one manager, the tag NiFe set on it)."""
    from core import ExperimentManager
    from gui.analyses.mini_origin import MiniOriginDialog
    from gui.plots import save_plot
    previous = export_headers.header_style()
    export_headers.set_header_style(export_headers.ONE_ROW)          # these tests check the one-row headers
    manager = ExperimentManager()
    experiments = load_experiments('HER_#1_*.DTA')[:2]
    for e in experiments:
        manager.add_experiment(e, e.folder)
    target = {'path': str(tmp_path / 'xy.xlsx')}
    monkeypatch.setattr(save_plot, 'ask_save_path', lambda *a, **k: target['path'])
    window = MiniOriginDialog(experiments, manager=manager)
    window.target = target
    yield window
    export_headers.set_header_style(previous)


def written(window):
    path = window.target['path']
    if path.endswith('.csv'):
        return pd.read_csv(path, sep='\t')
    rows = list(openpyxl.load_workbook(path, read_only=True).active.iter_rows(values_only=True))
    return pd.DataFrame(rows[1:], columns=rows[0])


def test_curves_have_sample_file_and_quantity(mini):
    mini.eksportuj_xy_do_pliku()
    table = written(mini)
    # no electrode area in these files: the plotted Y is the current, and the header says so
    assert list(table.columns) == ['input – HER_#1_#1 – E vs RHE [V]', 'input – HER_#1_#1 – I [A]',
                                   'input – HER_#1_#2 – E vs RHE [V]', 'input – HER_#1_#2 – I [A]']
    first = mini.serie[0]
    assert np.allclose(table.iloc[:len(first['x']), 0], first['x'])
    assert np.allclose(table.iloc[:len(first['y']), 1], first['y'])


def test_mean_with_band_and_mA(mini):
    mini.utworz_srednia_z_zaznaczonych()
    mini.ustaw_mnoznik_y(1)                                   # ×1000: A → mA
    mini.cmb_obszar_typ.setCurrentIndex(1)                    # min–max band
    mini.eksportuj_xy_do_pliku()
    table = written(mini)
    name = mini.serie[-1]['nazwa']
    assert list(table.columns) == [f'{name} – E vs RHE [V]', f'{name} – I [mA]', f'{name} – SD of I [mA]',
                                   f'{name} – I min [mA]', f'{name} – I max [mA]']
    assert np.allclose(table.iloc[:, 1], mini.serie[-1]['y'] * 1000)
    assert np.allclose(table.iloc[:, 3], mini.serie[-1]['y_min'] * 1000)


def test_renamed_curve_keeps_its_name_and_csv_has_the_same_headers(mini):
    mini.serie[1]['nazwa'] = 'Katoda po teście'
    mini.target['path'] = mini.target['path'].replace('.xlsx', '.csv')
    mini.eksportuj_xy_do_pliku()
    assert list(written(mini).columns)[2:] == ['Katoda po teście – E vs RHE [V]', 'Katoda po teście – I [A]']


def test_tag_replaces_the_sample(mini):
    sample = next(iter(mini.manager.samples.values()))
    sample.user_tag = 'NiFe'
    from gui.analyses.mini_origin import MiniOriginDialog
    window = MiniOriginDialog(sample.experiments, manager=mini.manager)
    window.target = mini.target
    window.eksportuj_xy_do_pliku()
    assert written(window).columns[0] == 'NiFe – HER_#1_#1 – E vs RHE [V]'


def test_old_headers(mini):
    export_headers.set_old_format(True)
    mini.eksportuj_xy_do_pliku()
    assert written(mini).columns[0] == f"X_{mini.serie[0]['nazwa']}"


@pytest.mark.parametrize('name, factor, expected', [('J_GEO [A/cm2]', 1, 'J_GEO [A/cm²]'), ('I [A]', 1000, 'I [mA]'),
                                                    ('Zreal [Ohm]', 1000, 'Zreal [×1000 Ohm]'), ('Y', 1000, 'Y [×1000]')])
def test_scaled_quantity(name, factor, expected):
    assert scaled_quantity(name, factor) == expected
