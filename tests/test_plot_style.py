"""Common "Czcionki i wygląd" settings of the analysis windows (gui/plots/plot_style.py)."""
import pytest
from matplotlib.figure import Figure

from conftest import load_experiments


@pytest.fixture
def fresh_style(qapp):
    """Start every test with the default settings."""
    from PyQt5.QtCore import QSettings
    from gui.plots.plot_style import SETTINGS_GROUP
    settings = QSettings()
    settings.remove(SETTINGS_GROUP)
    yield
    settings.remove(SETTINGS_GROUP)


def test_only_installed_fonts_are_offered(monkeypatch):
    from matplotlib import font_manager
    from gui.plots import plot_style
    fake = [type('F', (), {'name': n})() for n in ('Arial', 'DejaVu Sans')]
    monkeypatch.setattr(font_manager.fontManager, 'ttflist', fake)
    assert plot_style.available_families() == ['Arial', 'DejaVu Sans']


def test_apply_style_sets_fonts_and_keeps_them_after_zoom(fresh_style):
    from gui.plots.plot_style import PlotStyle, apply_style
    fig = Figure()
    ax = fig.add_subplot(111)
    ax.plot([0, 1, 2], [0, 1, 4], label='a')
    ax.set_xlabel('E [V]'); ax.set_title('T'); ax.legend()
    style = PlotStyle(family='DejaVu Sans', label_style='Pogrubiona kursywa', label_pt=14,
                      tick_pt=8, legend_pt=7, title_pt=16, grid='Wyłączona')
    apply_style(fig, style)
    fig.canvas.draw()
    assert ax.xaxis.label.get_fontsize() == 14 and ax.xaxis.label.get_fontweight() == 'bold'
    assert ax.xaxis.label.get_fontstyle() == 'italic' and ax.title.get_fontsize() == 16
    assert ax.get_legend().get_texts()[0].get_fontsize() == 7
    assert not any(line.get_visible() for line in ax.get_xgridlines())

    ax.set_xlim(0.2, 0.7)                   # zoom: matplotlib creates new tick labels
    fig.canvas.draw()
    assert {t.get_fontsize() for t in ax.get_xticklabels()} == {8}


def test_settings_are_shared_between_windows(fresh_style):
    from gui.plots.plot_style import PlotStylePanel, available_families
    first = PlotStylePanel()
    family = available_families()[-1]
    first.family.setCurrentText(family)
    first.label_pt.setValue(15)
    second = PlotStylePanel(with_size=True)
    assert second.style().family == family and second.style().label_pt == 15
    assert second.width_cm.value() == 15.0


def test_cdl_and_mini_origin_use_the_common_panel(fresh_style):
    from core import ExperimentManager
    from gui.analyses.double_layer import DoubleLayerCoreWidget
    from gui.analyses.mini_origin import MiniOriginDialog
    from gui.plots.plot_style import PlotStylePanel
    manager = ExperimentManager()
    cdl = DoubleLayerCoreWidget(manager=manager)
    assert isinstance(cdl.style_panel, PlotStylePanel)
    assert cdl.font_family_combo is cdl.style_panel.family          # former names still work
    cdl.axis_font_spin.setValue(17)

    lsv = load_experiments('HER_#1_*.DTA')[:2]
    mini = MiniOriginDialog(lsv, manager=manager)
    assert mini.spn_label_pt.value() == 17                          # the setting from the CDL window
    assert mini.ax.xaxis.label.get_fontsize() == 17
    mini.cmb_grid.setCurrentText('Wyłączona')
    assert not any(line.get_visible() for line in mini.ax.get_xgridlines())


def test_same_palette_everywhere():
    from gui.plots.painting import PALETTE
    from gui.analyses.mini_origin import PALETA_DOMYSLNA
    from gui.analyses.double_layer import DoubleLayerCoreWidget
    assert PALETA_DOMYSLNA == list(PALETTE)
    assert DoubleLayerCoreWidget.get_sample_color(type('W', (), {'sample_colors': {}})(), 's', 1) == PALETTE[1]
