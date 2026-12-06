"""Layout of the CDL window: fixed plots, the result box, the result table, units on the axes."""
import pytest

from conftest import load_experiments


def cdl_window(qapp, groups):
    """CDL window with the experiments of each (pattern, sample name) group analysed."""
    from core import ExperimentManager
    from gui.analyses.double_layer import DoubleLayerDialog
    manager, experiments = ExperimentManager(), []
    for pattern, name in groups:
        for e in load_experiments(pattern):
            e.folder = name                     # one sample per group (samples follow the folder)
            manager.add_experiment(e, sample_name=name)
            experiments.append(e)
    window = DoubleLayerDialog(manager.construct_tree(experiments), manager=manager)
    window.resize(1400, 800)
    window.show()
    qapp.processEvents()
    window.selector._move_all_to_right()
    qapp.processEvents()
    return window


@pytest.fixture
def one_sample(qapp):
    window = cdl_window(qapp, [('CV_ECSA_#1_*.DTA', 'Próbka A')])
    yield window
    window.close()


@pytest.fixture
def two_samples(qapp):
    window = cdl_window(qapp, [('CV_ECSA_#1_*.DTA', 'Próbka A'), ('CV_ECSA_#2_*.DTA', 'Próbka B')])
    yield window
    window.close()


def axes_positions(canvas):
    canvas.draw()
    return [tuple(round(v, 4) for v in ax.get_position().bounds) for ax in (canvas.ax_cv, canvas.ax_cdl)]


def test_plots_keep_their_size_after_calculate(one_sample):
    canvas = one_sample.analysis_widget.canvas
    before = axes_positions(canvas)
    one_sample.analysis_widget.run_cdl_calculation()
    assert axes_positions(canvas) == before
    one_sample.analysis_widget.run_cdl_calculation()        # a second time too
    assert axes_positions(canvas) == before


def test_result_box_in_the_upper_left_corner_inside_the_plot(one_sample):
    widget = one_sample.analysis_widget
    widget.run_cdl_calculation()
    canvas = widget.canvas
    canvas.draw()
    box = canvas.results_box
    assert box is not None and canvas.ax_cdl.get_legend() is None
    assert 'C$_{dl}$' in box.get_text() and 'µF' in box.get_text() and 'r$^2$' in box.get_text()
    renderer = canvas.get_renderer()
    plot, frame = canvas.ax_cdl.get_window_extent(renderer), box.get_bbox_patch().get_window_extent(renderer)
    assert plot.x0 <= frame.x0 and frame.x1 <= plot.x1 and plot.y0 <= frame.y0 and frame.y1 <= plot.y1
    assert frame.x0 - plot.x0 < plot.width / 4 and plot.y1 - frame.y1 < plot.height / 4


def test_no_hidden_multiplier_units_in_the_labels(one_sample):
    widget = one_sample.analysis_widget
    widget.run_cdl_calculation()
    canvas = widget.canvas
    canvas.draw()
    for ax in (canvas.ax_cv, canvas.ax_cdl):
        assert ax.yaxis.get_offset_text().get_text() == ''
    assert canvas.ax_cv.get_ylabel() == 'I [µA]'
    assert canvas.ax_cdl.get_ylabel().endswith('[µA]')
    # only the drawing is scaled: the data on the plot stay in A
    assert max(abs(y) for line in canvas.ax_cdl.lines for y in line.get_ydata()) < 1e-3


def test_several_samples_in_the_table(two_samples):
    widget = two_samples.analysis_widget
    widget.run_cdl_calculation()
    table = widget.results_table
    assert table.rowCount() == 2
    names = [table.item(row, 0).text() for row in range(2)]
    assert 'Próbka A' in names[0] and 'Próbka B' in names[1]
    assert all(table.item(row, 2).text().endswith('µF') for row in range(2))
    # one colour per sample, the same in the table and in the plot
    colours = {table.item(row, 0).foreground().color().name() for row in range(2)}
    assert len(colours) == 2


def test_plots_stacked_when_narrow_and_side_panels_can_be_hidden(one_sample, qapp):
    canvas = one_sample.analysis_widget.canvas
    assert canvas.stacked                      # the panels leave a narrow plot area
    one_sample.hide_panels_btn.setChecked(True)
    qapp.processEvents()
    assert not one_sample.left_widget.isVisible() and not one_sample.analysis_widget.control_scroll.isVisible()
    assert not canvas.stacked                  # now there is room for two plots side by side
    one_sample.hide_panels_btn.setChecked(False)
    qapp.processEvents()
    assert one_sample.left_widget.isVisible() and canvas.stacked


def test_margins_button_still_works_with_automatic_margins(qapp):
    from gui.plots.plotting_area import DoubleLayerCanvas
    canvas = DoubleLayerCanvas()
    assert canvas.figure.get_layout_engine() is not None
    canvas.toolbar.configure_subplots()
    canvas.figure.subplots_adjust(left=0.2)
    assert canvas.figure.subplotpars.left == 0.2


def test_with_prefix_and_tick_text():
    from gui.plots.plot_units import with_prefix, tick_text
    assert with_prefix(3.51e-6, 'F') == '3.51 µF'
    assert with_prefix(0.0175, 'A') == '17.5 mA'
    assert with_prefix(2.5, 'F') == '2.5 F'
    assert tick_text(-2.0000000000000003e-06, 1e6) == '−2'
    assert tick_text(4e-22, 1e6) == '0'
