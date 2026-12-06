"""Mean curves: interpolation onto a common grid, per branch, common range only."""
import math

import numpy as np
import pandas as pd
import pytest

from conftest import load_experiments
from core.functions.mean_curves import mean_curves, split_monotonic_branches

UP = np.linspace(0.1, 0.2, 101)
CV_X = np.concatenate([UP, UP[::-1][1:]])
CV_A = np.concatenate([np.full(101, 1.0), np.full(100, -1.0)])
CV_B = np.concatenate([np.full(101, 3.0), np.full(100, -3.0)])


# ---------- the function itself, on synthetic curves

def test_linear_curves_on_different_grids():
    xa = np.linspace(0.00, -0.60, 301)
    xb = np.linspace(-0.05, -0.55, 173)
    summary, interpolated, notes = mean_curves([(xa, 2 * xa + 1), (xb, 2 * xb + 3)], ['a', 'b'], 'E', 'J')

    assert np.allclose(summary['Mean J'], 2 * summary['E'] + 2)
    assert np.allclose(summary['Std J'], math.sqrt(2))                       # ddof = 1
    assert summary['E'].max() <= -0.05 + 1e-12 and summary['E'].min() >= -0.55 - 1e-12   # no extrapolation
    assert np.abs(np.diff(summary['E'])).max() == pytest.approx(0.5 / 172)    # coarsest median step
    assert summary['E'].iloc[0] > summary['E'].iloc[-1]                       # order of the scan kept
    assert list(interpolated.columns) == ['Branch', 'Direction', 'E', 'a', 'b'] and notes == []


def test_cv_branches_are_averaged_separately_despite_noise():
    noisy_x = CV_X + np.random.default_rng(0).normal(0, 1e-4, CV_X.size)    # 0.1 mV noise
    summary, _, _ = mean_curves([(CV_X, CV_A), (noisy_x, CV_B)], ['A', 'B'], 'E', 'I')
    assert list(summary.groupby('Branch')['Direction'].first()) == ['up', 'down']
    assert np.allclose(summary[summary.Branch == 1]['Mean I'], 2)
    assert np.allclose(summary[summary.Branch == 2]['Mean I'], -2)            # vertex not mixed in


def test_every_point_belongs_to_one_branch():
    branches = split_monotonic_branches(CV_X, CV_A)
    assert sum(len(x) for _, x, _ in branches) == len(CV_X)


def test_cv_starting_mid_window_has_three_branches():
    x = np.concatenate([np.linspace(0.15, 0.2, 51), np.linspace(0.2, 0.1, 101)[1:], np.linspace(0.1, 0.15, 51)[1:]])
    assert [d for d, _, _ in split_monotonic_branches(x, x)] == ['up', 'down', 'up']


def test_single_curve_has_nan_std():
    x = np.linspace(0, -0.6, 100)
    summary, _, _ = mean_curves([(x, 2 * x)], ['only'], 'E', 'J')
    assert summary['Std J'].isna().all() and (summary['N'] == 1).all()


def test_curves_with_different_branches_are_rejected():
    x = np.linspace(0, -0.6, 100)
    with pytest.raises(ValueError, match='tych samych gałęzi'):
        mean_curves([(CV_X, CV_A), (x, x)], ['cv', 'lsv'], 'E', 'J')


def test_curves_without_common_range_are_rejected():
    with pytest.raises(ValueError, match='wspólnego zakresu'):
        mean_curves([(np.linspace(0, 1, 50), np.zeros(50)), (np.linspace(2, 3, 50), np.zeros(50))], ['a', 'b'])


def test_duplicate_names_are_rejected():
    x = np.linspace(0, 1, 10)
    with pytest.raises(ValueError, match='unikalne'):
        mean_curves([(x, x), (x, x)], ['a', 'a'])


# ---------- the Mean window, on the sample files

@pytest.fixture
def mean_window(qapp, messages, analyses, no_modal_dialogs):
    from gui.analyses.mean_calculator import MeanCalculator

    def run(experiments):
        messages.clear()
        before = len(analyses.get_all())
        window = MeanCalculator(None, experiments)
        window.calculate_mean()
        return window, len(analyses.get_all()) == before + 1
    return run


def test_lsv_mean(mean_window):
    her = load_experiments('HER_#1_*.DTA')
    window, added = mean_window(her)
    summary = window.summary
    x = summary.iloc[:, 2]
    ranges = [(e.get_xy_data(0)[0].min(), e.get_xy_data(0)[0].max()) for e in her]

    assert added
    assert summary['Branch'].nunique() == 1 and (summary['N'] == len(her)).all()
    assert x.min() >= max(r[0] for r in ranges) - 1e-12 and x.max() <= min(r[1] for r in ranges) + 1e-12
    assert (summary.iloc[:, 4] > 0).all()                                      # std is not 0


def test_cv_mean_has_two_branches(mean_window):
    cv = load_experiments('CV_ECSA_#[12]_#1.DTA')          # samples #1 and #2, same scan rate
    window, added = mean_window(cv)
    assert added and list(window.summary.groupby('Branch')['Direction'].first()) == ['up', 'down']


def test_chronoamperometry_mean_has_one_branch(mean_window):
    window, added = mean_window(load_experiments('CHRONOPOINTS_#1_#1*.DTA'))
    assert added and window.summary['Branch'].nunique() == 1


def test_eis_is_blocked(mean_window, messages):
    experiments = load_experiments('EIS_POTENTIAL_*.DTA')[:2] + load_experiments('HER_#1_#1.DTA')
    _, added = mean_window(experiments)
    assert not added and any(title == 'EIS nie jest obsługiwane' for _, title, _ in messages)


def test_single_curve_reports_nan_std(mean_window, messages):
    window, added = mean_window(load_experiments('HER_#1_#1.DTA'))
    assert added and window.summary.iloc[:, 4].isna().all()
    assert any(title == 'Jedna krzywa' for _, title, _ in messages)


def test_different_quantities_are_rejected(mean_window, messages):
    her = load_experiments('HER_#1_*.DTA')
    her[0].set_area(0.196)                                  # J_GEO for one curve, I for the others
    _, added = mean_window(her)
    assert not added and any(title == 'Różne wielkości' for _, title, _ in messages)


def test_nothing_checked(qapp, messages, analyses, no_modal_dialogs):
    from gui.analyses.mean_calculator import MeanCalculator
    window = MeanCalculator(None, load_experiments('HER_#1_*.DTA'))
    for row in range(window.model.rowCount()):
        window.model.item(row, 1).setCheckState(0)
    window.calculate_mean()
    assert any(title == 'Zaznacz krzywe' for _, title, _ in messages)


def test_mean_analysis_exports_to_excel(mean_window, analyses, tmp_path):
    import openpyxl
    mean_window(load_experiments('HER_#1_*.DTA'))
    path = tmp_path / 'mean.xlsx'
    with pd.ExcelWriter(path, engine='openpyxl') as writer:
        for key, df in analyses.get_all()[-1].get_data().items():
            sheet = f'Mean Curve 12_{key}'
            assert len(sheet) <= 31
            df.to_excel(writer, sheet_name=sheet)
    assert set(openpyxl.load_workbook(path).sheetnames) == {'Mean Curve 12_Mean', 'Mean Curve 12_Interpolated'}
