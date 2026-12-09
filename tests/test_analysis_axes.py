"""Step 3 of the analysis windows: axis titles and units in Tafel, chronopoints, overpotentials, Mini Origin."""
from conftest import load_experiments


def test_tafel_axis_titles_and_derivative_range(qapp):
    from gui.plots.plotting_area import TafelCanvas
    import numpy as np
    lsv = load_experiments('HER_#1_*.DTA')[0]
    lsv.set_processing_parameters(geometrical_area=0.196, reference_potential=0.9)
    x, y = lsv.get_xy_tafel_data(0)
    canvas = TafelCanvas()
    canvas.plot_tafel(x, y, lsv)
    canvas.plot_derivative(x, np.gradient(y, x))
    assert canvas.tafel_cv.get_ylabel() == 'E vs RHE [V]'
    assert canvas.tafel_derivative.get_xlabel() == 'log$_{10}$|j$_{GEO}$| [A/cm²]'
    assert canvas.tafel_derivative.get_ylabel().endswith('[V/dec]')
    low, high = canvas.tafel_derivative.get_ylim()
    assert -1 <= low < high <= 1 and (low, high) != (-1, 1)     # from the data, never wider than before


def test_tafel_without_reference_potential_says_odn(qapp):
    from gui.plots.plotting_area import TafelCanvas
    lsv = load_experiments('HER_#1_*.DTA')[0]
    x, y = lsv.get_xy_tafel_data(0)
    canvas = TafelCanvas()
    canvas.plot_tafel(x, y, lsv)
    assert canvas.tafel_cv.get_ylabel() == 'E vs odn. [V]'


def test_chronopoints_in_readable_units_click_unchanged(qapp):
    from matplotlib.backend_bases import MouseEvent
    from gui.plots.plotting_area import ChronopointCanvas
    exp = load_experiments('CHRONOPOINTS_#1_#1.DTA')[0]
    x, y = exp.get_xy_data(0)
    canvas = ChronopointCanvas()
    canvas.resize(800, 500)
    canvas.plot_chrono(x, y, exp)
    canvas.set_Ru_and_potential_and_area(exp.Ru, exp.potential, exp.geometrical_area)
    canvas.draw()
    assert canvas.ax.yaxis.get_offset_text().get_text() == ''
    assert canvas.ax.get_ylabel() == 'j$_{GEO}$ [µA/cm²]' and canvas.ax.get_xlabel() == 't [s]'
    i = len(x) // 2
    px, py = canvas.ax.transData.transform((x.iloc[i], y.iloc[i]))
    canvas.on_click(MouseEvent('button_release_event', canvas, px, py, button=1))
    t, e, e_ir, j = canvas.get_data()
    assert (t, j) == (x.iloc[i], y.iloc[i])                      # stored in A/cm², as before
    assert 'µA/cm²' in canvas.ax.get_title()


def test_overpotential_list_shows_readable_unit(qapp):
    from core import ExperimentManager
    from gui.analyses.overpotentials import OverpotentialsWindow, density_hint
    lsv = load_experiments('HER_#1_*.DTA')[:1]
    manager = ExperimentManager()
    for e in lsv:
        manager.add_experiment(e, e.folder)
    window = OverpotentialsWindow(manager.construct_tree(lsv), manager=manager)
    window.line_edit.setText('-10')
    window.strip()
    edit, _ = window.densities[0]
    assert edit.text() == '-0.01'                                # the value used by the calculation
    assert window.density_hints[0].text() == '= −10 mA/cm²'
    assert density_hint('abc') == ''


def test_mini_origin_default_titles_from_plot_units(qapp):
    from gui.analyses.mini_origin import MiniOriginDialog
    lsv = load_experiments('HER_#1_*.DTA')[:2]
    mini = MiniOriginDialog(lsv)                                  # no area: the current is drawn
    assert mini.inp_xlabel.text() == 'E vs odn. [V]' and mini.inp_ylabel.text() == 'I [A]'
    assert mini.mnoznik_y() == 1.0                                # 1× by default
    assert [mini.grp_y_mult.button(i).text() for i in (0, 1)] == ['A', 'mA']      # the switch "Jednostka Y"
    mini.ustaw_mnoznik_y(1)
    assert mini.inp_ylabel.text() == 'I [mA]' and mini.mnoznik_y() == 1000.0
    mini.ustaw_mnoznik_y(0)
    assert mini.inp_ylabel.text() == 'I [A]'
    mini.ustaw_mnoznik_y(1)

    for e in lsv:
        e.set_processing_parameters(geometrical_area=0.196, reference_potential=0.9)
    mini = MiniOriginDialog(lsv)
    assert mini.inp_xlabel.text() == 'E vs RHE [V]' and mini.inp_ylabel.text() == 'j_{GEO} [A/cm²]'
    assert [mini.grp_y_mult.button(i).text() for i in (0, 1)] == ['A/cm²', 'mA/cm²']
    mini.ustaw_mnoznik_y(1)
    assert mini.inp_ylabel.text() == 'j_{GEO} [mA/cm²]'


def test_cdl_group_title_in_polish(qapp):
    from PyQt5.QtWidgets import QGroupBox
    from core import ExperimentManager
    from gui.analyses.double_layer import DoubleLayerCoreWidget
    widget = DoubleLayerCoreWidget(manager=ExperimentManager())
    titles = [box.title() for box in widget.findChildren(QGroupBox)]
    assert 'Ustawienia wykresu i analizy' in titles
