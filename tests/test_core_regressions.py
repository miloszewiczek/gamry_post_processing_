"""Regression tests for fixed bugs in core/ (no windows involved)."""
import contextlib
import copy
import io
import math

import numpy as np
import pandas as pd
import pytest

from conftest import input_files, load_experiments
from core import ExperimentManager, ExperimentLoader
from core.functions.functions import calc_first


# ---------- processing parameters

def test_parameters_set_after_processing_are_applied():
    her = load_experiments('HER_#1_#1.DTA')[0]
    her.set_processing_parameters(geometrical_area=0.196, reference_potential=0.2, Ru=5.0)
    data = her.get_plot_data()
    assert len(data) == 1 and list(data[0].columns) == ['E_iR vs RHE [V]', 'J_GEO [A/cm2]']


def test_ecsa_set_through_sample_is_applied():
    her = load_experiments('HER_#1_#1.DTA')[0]
    manager = ExperimentManager()
    sample = manager.add_experiment(her, her.folder)
    manager.apply_parameter([sample], 'ecsa', 2.5)
    assert 'J_ECSA [A/cm2]' in her.processed_data[0].columns


def test_setter_does_not_process_unprocessed_experiment():
    her = load_experiments('HER_#1_#1.DTA', process=False)[0]
    her.set_Ru(3.0)
    assert not her.isProcessed


# ---------- Tafel

def test_tafel_her_unchanged_from_previous_formula():
    her = load_experiments('HER_#1_#1.DTA')[0]
    j = her.processed_data[0]['J_GEO [A/cm2]']
    expected = np.log10(-j.where(j < 0))
    assert np.allclose(her.tafel_curves[0]['log10 J_GEO [A/cm2]'], expected, equal_nan=True)


def test_tafel_works_for_positive_current():
    her = load_experiments('HER_#1_#1.DTA')[0]
    oer = copy.deepcopy(her)
    for curve in oer.data_list:
        curve['Im'] = -curve['Im']
    oer.process_data()
    assert oer.tafel_curves[0]['log10 J_GEO [A/cm2]'].notna().sum() == \
           her.tafel_curves[0]['log10 J_GEO [A/cm2]'].notna().sum()


def test_one_tafel_curve_per_lsv_curve():
    her = load_experiments('HER_#1_#1.DTA')[0]
    her.data_list = [her.data_list[0], her.data_list[0].copy()]
    her.process_data()
    assert len(her.tafel_curves) == 2


# ---------- ExperimentManager / AnalysisManager helpers

@pytest.fixture
def manager_with_three():
    manager, loader = ExperimentManager(), ExperimentLoader()
    experiments = [loader.create_experiment(str(f)) for f in input_files('HER_#1_*.DTA')[:3]]
    for e in experiments:
        manager.add_experiment(e, e.folder)
    return manager, experiments


def test_filter_by_id(manager_with_three):
    manager, _ = manager_with_three
    assert [e.id for e in manager.filter_by_id([0, 2])] == [0, 2]


def test_filter_with_list_of_cycles(manager_with_three):
    manager, experiments = manager_with_three
    assert len(manager.filter(cycle=[1, 2])) == len([e for e in experiments if e.cycle in (1, 2)])


def test_filter_or_without_filters_returns_all(manager_with_three):
    manager, _ = manager_with_three
    assert len(manager.filter(inclusive=False)) == 3


def test_list_items_prints_table(manager_with_three):
    manager, _ = manager_with_three
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        manager.list_items()
    assert 'file name' in output.getvalue()


def test_delete_experiment_removes_it_from_sample(manager_with_three):
    manager, experiments = manager_with_three
    sample = next(iter(manager.samples.values()))
    manager.delete_experiment(experiments[0])
    assert experiments[0].id not in manager.dict_of_experiments
    assert experiments[0] not in sample.experiments


def test_deleting_last_experiment_removes_sample(manager_with_three):
    manager, experiments = manager_with_three
    for e in experiments:
        manager.delete_experiment_by_id(e.id)
    assert manager.samples == {}


def test_analysis_manager_helpers(analyses):
    from core.experiments.analysis import BaseAnalysis
    analysis = BaseAnalysis(data=pd.DataFrame({'a': [1]}), name='first')
    analyses.add_analysis(analysis)
    assert 'AnalysisManager' in repr(analyses)
    assert list(analyses) == [analysis]
    assert analyses.get_analysis_by_name('first') is analysis
    analyses.delete_analysis(analysis)
    assert analyses.get_all() == []


def test_get_data_default_argument():
    her = load_experiments('HER_#1_#1.DTA')[0]
    assert len(her.get_data()) == len(her.processed_data)


@pytest.mark.parametrize('point, array', [(0, [1.0, 2.0]), (-1, [0.0, 0.0])])
def test_calc_first_edge_cases(point, array):
    result = calc_first(point, pd.Series(array))
    assert result is not None and (isinstance(result, (int, np.integer)) or math.isnan(result))
