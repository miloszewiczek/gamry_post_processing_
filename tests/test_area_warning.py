"""Warning in the overpotential and chronoamperometry windows when the electrode area is not set."""
import numpy as np

from conftest import load_experiments


def tree(experiments):
    from core import ExperimentManager
    manager = ExperimentManager()
    for e in experiments:
        manager.add_experiment(e, e.folder)
    return manager, manager.construct_tree(experiments)


def test_overpotentials_window_warns_about_missing_area(qapp):
    from gui.analyses.overpotentials import OverpotentialsWindow
    lsv = load_experiments('HER_#1_*.DTA')[:3]
    lsv[0].set_area(0.196)
    manager, sample_tree = tree(lsv)
    window = OverpotentialsWindow(sample_tree, manager=manager)
    warning = window.area_warning
    assert warning.isVisibleTo(window)
    assert 'pomiarów: 2 z 3' in warning.text() and 'HER_#1_#2.DTA' in warning.text()
    assert 'HER_#1_#1.DTA' not in warning.text()


def test_no_warning_when_every_area_is_set(qapp):
    from gui.analyses.overpotentials import OverpotentialsWindow
    lsv = load_experiments('HER_#1_*.DTA')[:2]
    for e in lsv:
        e.set_area(0.196)
    manager, sample_tree = tree(lsv)
    window = OverpotentialsWindow(sample_tree, manager=manager)
    assert not window.area_warning.isVisibleTo(window)


def test_chronopoints_window_warns_about_missing_area(qapp):
    from gui.analyses.chronopoints import ChronopointsAnalysisWindow
    chrono = load_experiments('CHRONOPOINTS_#1_#1*.DTA', process=False)[:2]
    manager, sample_tree = tree(chrono)
    window = ChronopointsAnalysisWindow(sample_tree, manager=manager)
    assert window.area_warning.isVisibleTo(window)
    assert 'pomiarów: 2 z 2' in window.area_warning.text()


def test_warning_changes_no_calculation(qapp):
    """The values the windows read are the same as before: J_GEO = Im / area, area 1 if not set."""
    from gui.analyses.overpotentials import OverpotentialsWindow
    lsv = load_experiments('HER_#1_#1.DTA')
    manager, sample_tree = tree(lsv)
    before = lsv[0].get_xy_data(0)[1].to_numpy().copy()
    OverpotentialsWindow(sample_tree, manager=manager)
    after = lsv[0].get_xy_data(0)[1].to_numpy()
    np.testing.assert_array_equal(before, after)
    np.testing.assert_array_equal(after, lsv[0].data_list[0]['Im'].to_numpy())
