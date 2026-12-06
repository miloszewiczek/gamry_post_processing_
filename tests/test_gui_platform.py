"""GUI stage 1: shortcuts that suit macOS, Origin export only where it can work, safe deleting."""
import sys

import pandas as pd
import pytest
from PyQt5.QtWidgets import QAction, QMessageBox

from conftest import input_files


def shortcuts_of(window):
    return {a.text().replace('&', ''): [s.toString() for s in a.shortcuts()]
            for a in window.findChildren(QAction) if a.shortcuts()}


def test_no_shortcut_clashes_with_quit_or_close_window(main_window):
    # Qt turns Ctrl into ⌘ on macOS: Ctrl+Q would be ⌘Q (quit) and Ctrl+W ⌘W (close window)
    used = [key for keys in shortcuts_of(main_window).values() for key in keys]
    assert 'Ctrl+Q' not in used and 'Ctrl+W' not in used
    assert shortcuts_of(main_window)['Ustaw ECSA…'] == ['Ctrl+Shift+C']
    assert shortcuts_of(main_window)['Parametry pomiaru…'] == ['Ctrl+Shift+P']


@pytest.mark.parametrize('platform, expected', [('darwin', ['Del', 'Backspace']),
                                                ('win32', ['Del']), ('linux', ['Del'])])
def test_delete_keys_per_system(qapp, monkeypatch, platform, expected):
    from gui.widgets.gui_functions import delete_shortcuts
    monkeypatch.setattr(sys, 'platform', platform)
    assert [k.toString() for k in delete_shortcuts()] == expected


def test_delete_keys_in_tree_and_plot_list(main_window):
    from gui.widgets.gui_functions import delete_shortcuts
    expected = [k.toString() for k in delete_shortcuts()]
    assert shortcuts_of(main_window)['Usuń z listy'] == expected
    assert [s.key().toString() for s in main_window.plot_manager.delete_shortcuts] == expected


@pytest.mark.parametrize('platform, installed, expected', [('win32', True, True), ('win32', False, False),
                                                           ('darwin', True, False), ('linux', True, False)])
def test_origin_available(qapp, monkeypatch, platform, installed, expected):
    import importlib.util
    from gui.widgets.gui_functions import origin_available
    monkeypatch.setattr(sys, 'platform', platform)
    monkeypatch.setattr(importlib.util, 'find_spec', lambda name: object() if installed else None)
    assert origin_available() is expected


@pytest.mark.parametrize('available', [False, True])
def test_origin_buttons_only_where_origin_works(qapp, messages, analyses, no_modal_dialogs, monkeypatch, available):
    import main_app
    import gui.experiment_panel
    import gui.widgets.gui_functions
    monkeypatch.setattr(gui.experiment_panel, 'origin_available', lambda: available)
    monkeypatch.setattr(gui.widgets.gui_functions, 'origin_available', lambda: available)
    window = main_app.MainWindow([])
    assert window.experiment_panel.action_export_samples_to_origin.isVisible() is available

    from gui.widgets.pandas_viewer import AnalysisViewer
    viewer = AnalysisViewer(pd.DataFrame({'a': [1]}), parent_name='x', df_name='y')
    assert viewer.to_origin_btn.isVisibleTo(viewer) is available


@pytest.fixture
def two_loaded(main_window):
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_*.DTA')[:2])
    panel.tree_view.expandAll()
    panel.select_all_experiments_globally()
    return main_window, panel


def test_deleting_experiments_asks_first_no_keeps_them(two_loaded, monkeypatch):
    window, panel = two_loaded
    asked = []

    def answer_no(*args, **kwargs):
        asked.append(args[2])
        return QMessageBox.No
    monkeypatch.setattr(QMessageBox, 'question', staticmethod(answer_no))
    panel.delete_selected_items()
    assert len(asked) == 1 and 'HER_#1_#1.DTA' in asked[0] and 'nie zostaną usunięte' in asked[0]
    assert len(window.manager.dict_of_experiments) == 2


def test_deleting_experiments_asks_first_yes_deletes(two_loaded):
    window, panel = two_loaded                  # the messages fixture answers Yes
    panel.delete_selected_items()
    assert window.manager.dict_of_experiments == {}


def test_double_click_on_sample_prints_nothing(main_window, capsys):
    from PyQt5.QtCore import QModelIndex
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_*.DTA')[:1])
    sample_index = panel.proxy_model.index(0, 0, QModelIndex())
    panel.on_double_clicked(sample_index)
    assert capsys.readouterr().out == ''
