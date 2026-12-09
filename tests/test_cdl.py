"""Double-layer capacitance (CDL): difference and integral methods."""
import math

import numpy as np
import pandas as pd
import pytest
from scipy.stats import linregress

from conftest import load_experiments
from core.experiments import ECSA
from core.functions.functions import calculate_ECSA_from_slope

CDL = 4.0e-5        # F, known capacitance of the synthetic CV
I0 = -6.0e-6        # A, constant background current (as in the measured files)
R_LEAK = 2.0e-5     # A/V, current linear in E, identical on both branches


def synthetic_ecsa(scan_rate, start='lower', limits=(0.2, 0.1)):
    """One-cycle CV of an ideal capacitor plus background, as a processed ECSA experiment."""
    lo, hi = min(limits), max(limits)
    if start == 'lower':
        E = np.concatenate([np.linspace(lo, hi, 101), np.linspace(hi, lo, 101)[1:]])
        direction = np.concatenate([np.ones(101), -np.ones(100)])
    else:   # start mid-window: up, down to the lower vertex, up back to the middle
        mid = (lo + hi) / 2
        E = np.concatenate([np.linspace(mid, hi, 51), np.linspace(hi, lo, 101)[1:], np.linspace(lo, mid, 51)[1:]])
        direction = np.concatenate([np.ones(51), -np.ones(100), np.ones(50)])
    I = direction * CDL * scan_rate + I0 + R_LEAK * (E - lo)
    e = ECSA('synthetic.DTA', None, 0, 'ECSA', 1)
    e.meta_data = {'VLIMIT1': limits[0], 'VLIMIT2': limits[1], 'SCANRATE': scan_rate * 1000}
    e.data_list = [pd.DataFrame({'Vf': E, 'Im': I})]
    e.process_data()
    return e


@pytest.mark.parametrize('start', ['lower', 'middle'])
def test_synthetic_cv_gives_known_cdl(start):
    experiments = [synthetic_ecsa(v, start) for v in (0.01, 0.02, 0.05, 0.1)]
    fit = calculate_ECSA_from_slope(experiments, 0.15, [0])['df_fitting']
    assert fit['Cdl [F]'][0] == pytest.approx(CDL, rel=1e-3)
    # the integral method is slightly low because of the finite sampling at the vertices
    assert fit['Cdl integral [F]'][0] == pytest.approx(CDL, rel=2e-2)
    assert fit['Slope'][0] == pytest.approx(2 * CDL, rel=1e-3)      # 'Slope' keeps its old meaning


def test_difference_is_anodic_minus_cathodic():
    e = synthetic_ecsa(0.05)
    assert e.calculate_difference_at_potential(0.15, [0]) == pytest.approx(2 * CDL * 0.05, rel=1e-9)


@pytest.mark.parametrize('limits, outside', [((0.2, 0.1), 0.05), ((0.1, 0.2), 0.25)])
def test_potential_range_check_for_both_vlimit_orders(limits, outside):
    e = synthetic_ecsa(0.05, limits=limits)
    assert e.calculate_difference_at_potential(outside, [0]) is None
    assert e.calculate_difference_at_potential(0.15, [0]) is not None


def test_integral_does_not_use_abs_of_current():
    """With abs(I) the integral was ~2x the background current and did not grow with scan rate."""
    experiments = load_experiments('CV_ECSA_#1_*.DTA')
    rates = [e.meta_data['SCANRATE'] for e in experiments]
    integrals = [e.calculate_CDL_integral([0]) for e in experiments]
    assert np.corrcoef(rates, integrals)[0, 1] > 0.99


def test_integral_fit_uses_integral_column():
    experiments = load_experiments('CV_ECSA_#1_*.DTA')
    data = calculate_ECSA_from_slope(experiments, 0.15, None)['df_data']
    expected = linregress(data['Scanrate [V/s]'], data['Integral [A]'])
    assert np.allclose(data['Integrate fit [A]'], data['Scanrate [V/s]'] * expected.slope + expected.intercept)
    assert not np.allclose(data['Integrate fit [A]'], data['Line fit [A]'], rtol=0, atol=1e-12)


def test_cdl_integral_works_on_unprocessed_data():
    experiment = load_experiments('CV_ECSA_#1_#1.DTA', process=False)[0]
    experiment.load_all()
    assert math.isfinite(experiment.calculate_CDL_integral())


# Cdl [F] of the sample files, recorded before the CDL code was changed (commit d5776b4):
# slope / 2 of the difference and of the integral method, at 0.15 V, per cycle.
REFERENCE_CDL = {
    ('#1', 0): (3.9071110298487594e-05, 3.918494371426947e-05),
    ('#1', 1): (3.978045681856743e-05, 3.9491480981849284e-05),
    ('#1', 2): (3.954875295677817e-05, 3.966470775249177e-05),
    ('#2', 0): (3.66682930606845e-05, 3.7038895368294725e-05),
    ('#2', 1): (3.7967791880545746e-05, 3.851877916731856e-05),
    ('#2', 2): (3.76631895154903e-05, 3.8725296253015933e-05),
}


@pytest.mark.parametrize('sample', ['#1', '#2'])
def test_cdl_values_of_sample_files_unchanged(sample):
    experiments = load_experiments(f'CV_ECSA_{sample}_*.DTA')
    for cycle in range(3):
        fit = calculate_ECSA_from_slope(experiments, experiments[0].get_half_potential(), [cycle])['df_fitting']
        diff, integral = REFERENCE_CDL[(sample, cycle)]
        assert fit['Cdl [F]'][0] == pytest.approx(diff, rel=1e-9)
        assert fit['Cdl integral [F]'][0] == pytest.approx(integral, rel=1e-9)


def test_cdl_window(qapp):
    from core import ExperimentManager
    from gui.analyses.double_layer import DoubleLayerCoreWidget
    manager = ExperimentManager()
    for e in load_experiments('CV_ECSA_*.DTA'):
        manager.add_experiment(e, e.folder)
    widget = DoubleLayerCoreWidget(manager)
    widget.set_experiments(list(manager.dict_of_experiments.values()))
    widget.run_cdl_calculation()

    assert {'Slope', 'Cdl [F]', 'Cdl integral [F]'} <= set(widget.fitting_data.columns)
    assert widget.curve_combobox.currentText() == '2'      # default: last cycle common to all files
    # the result is in a box on the fit plot and in the table under the plots (no legend)
    assert 'C$_{dl}$' in widget.canvas.results_box.get_text()
    assert widget.results_table.rowCount() == len(widget.fitting_data)


def test_negative_potentials_give_known_cdl():
    """A CV window below 0 V (e.g. vs Hg/HgO): the calculation works the same as above 0 V."""
    experiments = [synthetic_ecsa(v, limits=(-0.1, -0.2)) for v in (0.01, 0.02, 0.05, 0.1)]
    fit = calculate_ECSA_from_slope(experiments, -0.15, [0])['df_fitting']
    assert fit['Cdl [F]'][0] == pytest.approx(CDL, rel=1e-3)


def test_cdl_window_accepts_negative_potentials(qapp):
    """The potential field took only values >= 0: a negative middle of the window became 0."""
    from core import ExperimentManager
    from gui.analyses.double_layer import DoubleLayerCoreWidget
    manager = ExperimentManager()
    experiments = load_experiments('CV_ECSA_#1_*.DTA')
    for e in experiments:
        e.meta_data = {k: v for k, v in e.meta_data.items() if not k.endswith('_ADJUSTED')}
        e.meta_data['VLIMIT1'], e.meta_data['VLIMIT2'] = -0.1, -0.3
        manager.add_experiment(e, e.folder)
    widget = DoubleLayerCoreWidget(manager)
    widget.set_experiments(list(manager.dict_of_experiments.values()))
    assert widget.potential_spinbox.value() == pytest.approx(-0.2)
    widget.potential_spinbox.setValue(-0.25)
    assert widget.potential_spinbox.value() == pytest.approx(-0.25)


def cdl_export(tmp_path, monkeypatch, style):
    """The CDL window export of the CV_ECSA_#1 files (sample 'input'), headers as in the other exports."""
    import openpyxl
    from core import ExperimentManager
    from gui import export_headers
    from gui.analyses.double_layer import DoubleLayerCoreWidget
    from gui.plots import save_plot
    manager = ExperimentManager()
    for e in load_experiments('CV_ECSA_#1_*.DTA'):
        manager.add_experiment(e, e.folder)
    widget = DoubleLayerCoreWidget(manager)
    widget.set_experiments(list(manager.dict_of_experiments.values()))
    widget.run_cdl_calculation()
    target = tmp_path / 'cdl.xlsx'
    monkeypatch.setattr(save_plot, 'ask_save_path', lambda *a, **k: str(target))
    previous = export_headers.header_style()
    export_headers.set_header_style(style)
    try:
        widget.export_cdl_and_cv_to_excel()
    finally:
        export_headers.set_header_style(previous)
    book = openpyxl.load_workbook(target, read_only=True)
    return {name: list(book[name].iter_rows(values_only=True)) for name in book.sheetnames}, widget


def test_cdl_export_has_readable_headers(qapp, tmp_path, monkeypatch, messages):
    sheets, widget = cdl_export(tmp_path, monkeypatch, 'jeden_wiersz')
    fit = sheets['CDL_Wyniki_Nachylenie']
    assert fit[0][:6] == ('Sample', 'Cycle', 'Potential [V]', 'Slope [F]', 'Intercept [A]', 'R² [-]')
    assert fit[1][3] == widget.fitting_data['Slope'].iloc[0]                      # the number as calculated
    line = sheets['CDL_Prosta_XY_LabPlot'][0]
    assert all(h.startswith('input – ') and ' – Potential = ' in h and h.endswith(']') for h in line)
    curves = sheets['CV_Krzywe_XY_LabPlot']
    assert curves[0][:2] == ('input – CV_ECSA_#1_#1 – Curve 2 – E vs RHE [V]', 'input – CV_ECSA_#1_#1 – Curve 2 – I [A]')
    assert all(isinstance(v, float) for v in curves[1])
    assert messages[-1][0] == 'information'


def test_cdl_export_old_headers(qapp, tmp_path, monkeypatch, messages):
    sheets, _ = cdl_export(tmp_path, monkeypatch, 'stary')
    assert sheets['CDL_Wyniki_Nachylenie'][0][:4] == ('Tag', 'Sample', 'Cycle', 'Potential [V]')
    assert sheets['CV_Krzywe_XY_LabPlot'][0][0] == 'X_Potential_input_CV_ECSA_#1_#1.DTA'


def test_cdl_export_two_header_rows(qapp, tmp_path, monkeypatch, messages):
    sheets, _ = cdl_export(tmp_path, monkeypatch, 'dwa_wiersze')
    curves = sheets['CV_Krzywe_XY_LabPlot']
    assert curves[0][:2] == ('input – CV_ECSA_#1_#1 – Curve 2', None)                    # merged over X and Y
    assert curves[0][2].startswith('input – CV_ECSA_#1_#') and curves[0][3] is None
    assert curves[1][:2] == ('E vs RHE [V]', 'I [A]')
    assert all(isinstance(v, float) for v in curves[2])
    assert sheets['CDL_Wyniki_Nachylenie'][0][:3] == ('Sample', 'Cycle', 'Potential [V]')   # one row: no measurement over it
