"""Entries of the right-click menus of the experiment tree."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QMenu

from conftest import input_files


def menu_actions(menu: QMenu) -> dict:
    """All actions of a menu and its submenus, by text."""
    found = {}
    for action in menu.actions():
        if action.menu():
            found.update(menu_actions(action.menu()))
        elif action.text():
            found[action.text()] = action
    return found


def test_ecsa_option_opens_cdl_window_with_the_clicked_files(main_window, monkeypatch):
    import gui.analyses.double_layer
    panel = main_window.experiment_panel
    panel.load_data(input_files('CV_ECSA_#1_*.DTA')[:3] + input_files('HER_#1_*.DTA')[:1])
    cv = [e for e in main_window.manager.dict_of_experiments.values() if 'CV_ECSA' in e.file_path]
    her = [e for e in main_window.manager.dict_of_experiments.values() if 'HER' in e.file_path]

    opened = []

    class FakeDialog:
        def __init__(self, tree, manager=None, parent=None):
            opened.append(tree)

        def exec(self):
            return 0
    monkeypatch.setattr(gui.analyses.double_layer, 'DoubleLayerDialog', FakeDialog)

    menu = QMenu()
    panel._build_experiment_menu(menu, cv[:2] + her)        # two CVs and one LSV right-clicked
    action = menu_actions(menu)['Oblicz Cdl i ECSA w oknie CDL (2)']
    action.trigger()

    assert len(opened) == 1
    in_window = [e for experiments in opened[0].values() for e in experiments]
    assert sorted(e.id for e in in_window) == sorted(e.id for e in cv[:2])


def test_cdl_menu_entry_still_uses_the_selection(main_window, monkeypatch):
    import gui.analyses.double_layer
    panel = main_window.experiment_panel
    panel.load_data(input_files('CV_ECSA_#1_*.DTA')[:2])
    panel.tree_view.expandAll()
    panel.select_all_experiments_globally()
    opened = []

    class FakeDialog:
        def __init__(self, tree, manager=None, parent=None):
            opened.append(tree)

        def exec(self):
            return 0
    monkeypatch.setattr(gui.analyses.double_layer, 'DoubleLayerDialog', FakeDialog)

    panel.action_double_layer.trigger()                     # menu Analysis / Alt+1
    assert sum(len(v) for v in opened[0].values()) == 2


def test_processing_updates_the_sample_colour_and_keeps_the_tree_open(main_window):
    """After "Przelicz" the sample turns green at once (as in the GitHub version), without
    rebuilding the tree: what is expanded stays expanded."""
    from gui import theme
    from conftest import input_files
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_#[12].DTA'))
    sample_item = panel.model.item(0)
    sample = sample_item.data(Qt.UserRole)
    assert sample_item.foreground().color() != theme.color('status_ok')
    index = panel.proxy_model.mapFromSource(sample_item.index())
    panel.tree_view.expand(index)
    panel._bulk_process(list(sample.experiments))
    assert sample_item.foreground().color() == theme.color('status_ok')
    assert all(sample_item.child(r, 0).foreground().color() == theme.color('status_ok')
               for r in range(sample_item.rowCount()))
    assert panel.tree_view.isExpanded(index)
