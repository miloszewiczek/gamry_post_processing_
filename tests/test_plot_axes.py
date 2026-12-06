"""Main plot: axis titles follow the drawn columns, readable units, no mixing of quantities."""
import numpy as np
import pytest

from conftest import input_files, load_experiments


def canvas():
    from gui.plots.plotting_area import PlottingCanvas
    c = PlottingCanvas(auto_margins=True)
    c.resize(800, 500)
    return c


def first(pattern):
    return load_experiments(pattern)[0]


def draw(exps):
    c = canvas()
    c.plot_experiments([(e, f'C{i}') for i, e in enumerate(exps)])
    c.draw()
    return c


def y_offset(c):
    return c.axes.yaxis.get_offset_text().get_text()


def test_lsv_current_in_ma_with_the_right_values(qapp):
    her = first('HER_#1_#1.DTA')
    c = draw([her])
    assert c.axes.get_ylabel() == 'I [mA]'
    assert c.axes.get_xlabel() == 'E vs odn. [V]'          # no reference potential set
    raw = her.get_plot_data()[0].iloc[:, 1].to_numpy()
    drawn = c.axes.lines[0].get_ydata()
    np.testing.assert_allclose(drawn, raw * 1e3)            # the same numbers, in mA
    assert y_offset(c) == ''                                # no hidden multiplier


def test_cv_current_in_microamperes(qapp):
    cv = first('CV_ECSA_#1_#1.DTA')
    c = draw([cv])
    assert c.axes.get_ylabel() == 'I [µA]'
    assert y_offset(c) == ''
    assert 1 <= np.nanmax(np.abs(c.axes.lines[0].get_ydata())) < 1000


def test_current_density_and_rhe_after_parameters(qapp):
    her = first('HER_#1_#1.DTA')
    her.set_processing_parameters(geometrical_area=0.196, reference_potential=0.9, Ru=0)
    c = draw([her])
    assert c.axes.get_ylabel() == 'j$_{GEO}$ [mA/cm²]'
    assert c.axes.get_xlabel() == 'E vs RHE [V]'


def test_chronoamperometry_and_ocp_have_their_own_axes(qapp):
    chrono = first('CHRONOPOINTS_#1_#1.DTA')
    c = draw([chrono])
    assert c.axes.get_xlabel() == 't [s]'
    assert c.axes.get_ylabel().startswith('j$_{GEO}$ [')
    ocp = first('OCP.DTA')
    c = draw([ocp])
    assert c.axes.get_xlabel() == 't [s]' and c.axes.get_ylabel() == 'E vs odn. [V]'


def test_eis_axes(qapp):
    eis = first('EIS_POTENTIAL_#1_#1.DTA')
    c = draw([eis])
    assert c.axes.get_xlabel() == 'Z′ [Ω]' and c.axes.get_ylabel() == '−Z″ [Ω]'


def test_current_and_current_density_are_not_drawn_together(qapp):
    her = first('HER_#1_#1.DTA')
    her.set_processing_parameters(geometrical_area=0.196)
    cv = first('CV_ECSA_#1_#1.DTA')                         # no area: I [A]
    c = draw([her, cv])
    assert [l.get_label() for l in c.axes.lines if not l.get_label().startswith('_')] == ['HER_#1_#1']
    assert c.plot_status['level'] == 'block'
    assert [e for e, _ in c.plot_status['skipped']] == [cv]
    assert 'I [A] zamiast j_GEO [A/cm²]' in c.plot_status['message']
    assert c.axes.get_ylabel() == 'j$_{GEO}$ [mA/cm²]'      # the axis of the first curve


def test_rhe_and_reference_electrode_are_not_drawn_together(qapp):
    a, b = load_experiments('HER_#1_*.DTA')[:2]
    a.set_processing_parameters(reference_potential=0.9)
    c = draw([a, b])
    assert c.plot_status['level'] == 'block'
    assert 'E vs odn. [V] zamiast E vs RHE [V]' in c.plot_status['message']


def test_e_and_e_ir_together_with_a_warning(qapp):
    a, b = load_experiments('HER_#1_*.DTA')[:2]
    a.set_processing_parameters(reference_potential=0.9, Ru=2.0)
    b.set_processing_parameters(reference_potential=0.9)
    c = draw([a, b])
    labels = [l.get_label() for l in c.axes.lines if not l.get_label().startswith('_')]
    assert labels == ['HER_#1_#1 (korekcja iR)', 'HER_#1_#2']
    assert c.axes.get_xlabel() == 'E, E$_{iR}$ vs RHE [V]'
    assert c.plot_status['level'] == 'warning' and 'korekcja iR' in c.plot_status['message']


def test_only_ir_corrected_curves_need_no_warning(qapp):
    a = first('HER_#1_#1.DTA')
    a.set_processing_parameters(reference_potential=0.9, Ru=2.0)
    c = draw([a])
    assert c.axes.get_xlabel() == 'E$_{iR}$ vs RHE [V]'
    assert c.plot_status['message'] == '' and c.axes.lines[0].get_label() == 'HER_#1_#1'


def test_yellow_bar_and_grey_list_item_in_the_window(main_window):
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_#1.DTA') + input_files('CV_ECSA_#1_#1.DTA'))
    her, cv = sorted(main_window.manager.dict_of_experiments.values(), key=lambda e: e.file_name)[::-1]
    her.set_processing_parameters(geometrical_area=0.196)
    main_window.plot_manager.add_plots([her, cv])
    notice = main_window.draw_panel.notice
    assert notice.isVisibleTo(main_window.draw_panel) and 'Nie narysowano krzywych: 1' in notice.text()
    items = {i.data(256): i for i in main_window.plot_manager.items()}
    assert items[cv].foreground().color().name() == '#808080'
    assert 'Nie narysowano' in items[cv].toolTip()

    main_window.plot_manager.list_widget.setCurrentItem(items[cv])
    main_window.plot_manager.delete_plot()
    assert not notice.isVisibleTo(main_window.draw_panel)


def test_plot_follows_new_parameters(main_window, monkeypatch):
    from PyQt5.QtWidgets import QDialog
    import gui.experiment_panel as ep
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_#1.DTA'))
    her = next(iter(main_window.manager.dict_of_experiments.values()))
    main_window.plot_manager.add_plots([her])
    axes = main_window.draw_panel.Canvas.axes
    assert axes.get_ylabel() == 'I [mA]'

    class FakeAreaDialog:
        def __init__(self, experiments, manager):
            pass
        def load_from_settings(self):
            pass
        def exec(self):
            return QDialog.Accepted
        def get_data(self):
            return {'geometrical_area': 0.196, 'reference_potential': 0.9, 'Ru': 0}
        def save_to_settings(self):
            pass
    monkeypatch.setattr(ep, 'AreaDialog', FakeAreaDialog)
    panel._open_area_dialog([her])
    axes = main_window.draw_panel.Canvas.axes
    assert axes.get_ylabel() == 'j$_{GEO}$ [mA/cm²]' and axes.get_xlabel() == 'E vs RHE [V]'


@pytest.mark.parametrize('values, unit, factor', [([0.0175], 'mA', 1e3), ([6e-6], 'µA', 1e6),
                                                  ([2.5], 'A', 1.0), ([3e-10], 'nA', 1e9), ([0.0], 'A', 1.0)])
def test_choose_scale(values, unit, factor):
    from gui.plots.plot_units import choose_scale, quantity_of
    f, u = choose_scale(values, quantity_of('I [A]'))
    assert u == unit and f == pytest.approx(factor)
