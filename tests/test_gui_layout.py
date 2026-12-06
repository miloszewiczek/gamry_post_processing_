"""GUI stage 3: layout B, plot toolbar, legend with file names, margins, distinct colours."""
from types import SimpleNamespace

import pytest
from PyQt5.QtCore import Qt

from conftest import input_files


@pytest.fixture
def plotted(main_window):
    """Three HER curves and one CV on the plot."""
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_*.DTA')[:3] + input_files('CV_ECSA_#1_*.DTA')[:1])
    panel.tree_view.expandAll()
    panel.select_all_experiments_globally()
    main_window.handle_plotting()
    return main_window


def legend_texts(window):
    legend = window.draw_panel.Canvas.axes.get_legend()
    return [t.get_text() for t in legend.get_texts()] if legend else []


def test_layout_b(main_window):
    assert main_window.main_splitter.widget(0) is main_window.experiment_panel
    assert main_window.right_splitter.widget(0) is main_window.draw_panel
    tabs = main_window.bottom_tabs
    assert [tabs.tabText(i) for i in range(tabs.count())] == \
           ['Krzywe na wykresie', 'Wyniki analiz', 'Szczegóły pomiaru']
    assert main_window.right_splitter.orientation() == Qt.Orientation.Vertical


def test_window_fits_a_macbook_air(main_window):
    assert main_window.width() <= 1400 and main_window.height() <= 860
    assert main_window.minimumWidth() <= 1280 and main_window.minimumHeight() <= 760


def test_plot_toolbar_in_polish_without_subplots(main_window):
    toolbar = main_window.draw_panel.toolbar
    tips = [a.toolTip() for a in toolbar.actions() if a.toolTip()]
    assert any(t.startswith('Cały wykres') for t in tips)
    assert any(t.startswith('Zapisz wykres') for t in tips)
    assert not any('subplots' in t.lower() for t in tips)


def test_legend_shows_file_names_once_per_measurement(plotted):
    exps = [e for e in plotted.manager.dict_of_experiments.values()]
    names = sorted(e.file_name.removesuffix('.DTA') for e in exps)
    assert sorted(legend_texts(plotted)) == names
    items = plotted.plot_manager.items()
    assert sorted(i.text() for i in items) == names


def test_curves_have_different_colours(plotted):
    colours = plotted.plot_manager.used_colors()
    assert len(colours) == 4 and len(set(colours)) == 4
    drawn = {line.get_color() for line in plotted.draw_panel.Canvas.axes.lines}
    assert len(drawn) == 4


def test_freed_colour_is_reused_not_duplicated(plotted):
    manager = plotted.plot_manager
    first = manager.items()[0]
    freed = first.data(Qt.ItemDataRole.UserRole + 1)
    manager.list_widget.setCurrentItem(first)
    manager.delete_plot()
    panel = plotted.experiment_panel
    panel.load_data(input_files('HER_#2_*.DTA')[:1] or input_files('CV_ECSA_#1_*.DTA')[:1])
    new = [e for e in plotted.manager.dict_of_experiments.values()
           if e not in [i.data(Qt.ItemDataRole.UserRole) for i in manager.items()]]
    manager.add_plots(new[:1])
    colours = manager.used_colors()
    assert len(colours) == len(set(colours)) and freed in colours


def test_margins_keep_labels_inside(plotted):
    canvas = plotted.draw_panel.Canvas
    canvas.resize(500, 300)                       # a small plot, e.g. with the bottom panel open
    canvas.draw()
    renderer = canvas.get_renderer()
    fig_box = canvas.fig.bbox
    for artist in (canvas.axes.xaxis.label, canvas.axes.yaxis.label):
        box = artist.get_window_extent(renderer)
        assert box.x0 >= fig_box.x0 - 1 and box.y0 >= fig_box.y0 - 1
        assert box.x1 <= fig_box.x1 + 1 and box.y1 <= fig_box.y1 + 1


def test_same_file_name_in_two_folders_gets_the_folder():
    from gui.plots.plotting_area import plot_labels
    a = SimpleNamespace(file_path='/x/Probka_A/HER_#1_#1.DTA', id=1)
    b = SimpleNamespace(file_path='/x/Probka_B/HER_#1_#1.DTA', id=2)
    c = SimpleNamespace(file_path='/x/Probka_B/HER_#1_#1.DTA', id=3)     # duplicated
    d = SimpleNamespace(file_path='/x/Probka_B/OER.DTA', id=4)
    assert plot_labels([a, b, c, d]) == ['Probka_A/HER_#1_#1', 'Probka_B/HER_#1_#1 (ID 2)',
                                         'Probka_B/HER_#1_#1 (ID 3)', 'OER']


def test_empty_plot_shows_a_hint(main_window):
    from gui.plots.plotting_area import EMPTY_PLOT_HINT
    texts = [t.get_text() for t in main_window.draw_panel.Canvas.axes.texts]
    assert EMPTY_PLOT_HINT in texts


def test_bottom_panel_can_be_hidden_and_shown(main_window):
    main_window.show()
    main_window.right_splitter.setSizes([500, 180])
    height = main_window.right_splitter.sizes()[1]
    main_window.action_toggle_bottom.setChecked(False)
    assert main_window.right_splitter.sizes()[1] == 0
    main_window.action_toggle_bottom.setChecked(True)
    assert main_window.right_splitter.sizes()[1] == height       # the height it had before
    main_window.right_splitter.setSizes([680, 0])                # dragged closed
    main_window._sync_bottom_panel_action()
    assert not main_window.action_toggle_bottom.isChecked()


def test_details_tab_follows_the_selection(main_window):
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_*.DTA')[:2])
    panel.tree_view.expandAll()
    exps = list(main_window.manager.dict_of_experiments.values())
    exps[0].geometrical_area = 0.196
    panel.select_all_experiments_globally()
    values = main_window.details.values()
    assert values['Powierzchnia'] == '(różne)'
    assert values['Typ'] == type(exps[0]).__name__

    main_window.details.show_selection('EXPERIMENT', [exps[0]])
    values = main_window.details.values()
    assert values['Plik'] == exps[0].file_name
    assert values['Powierzchnia'] == '0.196 cm²'
    assert 'nie ustawiono' in values['ECSA']


def test_details_tab_is_view_only(main_window):
    from PyQt5.QtWidgets import QLineEdit, QSpinBox, QDoubleSpinBox
    details = main_window.details
    assert not details.findChildren(QLineEdit) + details.findChildren(QSpinBox) + details.findChildren(QDoubleSpinBox)
