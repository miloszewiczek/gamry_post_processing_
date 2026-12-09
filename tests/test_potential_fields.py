"""Potential fields take negative values too (they took only >= 0, a negative value became 0 without a word)."""
import pytest

from conftest import load_experiments


def test_parameters_dialog_takes_negative_reference_potentials(qapp, no_modal_dialogs):
    from core import ExperimentManager
    from gui.dialogs.parameters_dialog import AreaDialog
    lsv = load_experiments('HER_#1_#1.DTA')
    manager = ExperimentManager()
    for e in lsv:
        manager.add_experiment(e, e.folder)
    dialog = AreaDialog(experiments=lsv, manager=manager)
    dialog.pH_DoubleBox.setValue(0)
    dialog.offset_DoubleBox.setValue(-0.012)               # e.g. an offset from a calibration
    dialog.standard_potential_DoubleBox.setValue(-0.5)
    assert dialog.offset_DoubleBox.value() == pytest.approx(-0.012)
    assert dialog.standard_potential_DoubleBox.value() == pytest.approx(-0.5)
    assert dialog.calculate_final_potential() == pytest.approx(-0.512)
    assert dialog.final_potential.value() == pytest.approx(-0.512)
    dialog.standard_potential_DoubleBox.setValue(0.098)    # Hg/HgO at pH 14: as before
    dialog.pH_DoubleBox.setValue(14)
    assert dialog.final_potential.value() == pytest.approx(round(0.098 - 0.012 + 0.059 * 14, 3))


def test_overpotentials_take_a_negative_reaction_potential(qapp, no_modal_dialogs):
    from core import ExperimentManager
    from gui.analyses.overpotentials import OverpotentialsWindow
    lsv = load_experiments('HER_#1_#1.DTA')
    manager = ExperimentManager()
    for e in lsv:
        manager.add_experiment(e, e.folder)
    window = OverpotentialsWindow(manager.construct_tree(lsv), manager=manager)
    window.reference_potentials.setCurrentText('Własny')
    window.reference_potential_line_edit.setValue(-0.11)
    assert window.reference_potential_line_edit.value() == pytest.approx(-0.11)
