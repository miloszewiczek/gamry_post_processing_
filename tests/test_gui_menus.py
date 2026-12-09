"""GUI stage 2: Polish menus, one toolbar, every former function still reachable."""
from PyQt5.QtWidgets import QAction, QToolBar, QToolButton

from conftest import input_files


# Every action the panel had before stage 2 (plus the new "Średnia krzywa…" entry)
ALL_ACTIONS = ['action_load_files', 'action_load_folder', 'action_load_pickle', 'action_save_pickle',
               'action_delete', 'action_copy', 'action_set_tag', 'action_select_samples',
               'action_select_experiments', 'action_expand_all', 'action_open_area_dialog',
               'action_set_ecsa', 'action_double_layer', 'action_overpotentials', 'action_tafel',
               'action_chronopoints', 'action_mean', 'action_mini_origin', 'action_deareis',
               'action_save_all', 'action_save_excel_summary', 'action_export_to_hd5', 'action_export_to_zview',
               'action_headers_two_rows', 'action_headers_one_row', 'action_old_headers',
               'action_export_samples_to_origin']


def menu_titles(window):
    return [a.text() for a in window.menuBar().actions()]


def test_menus_in_polish(main_window):
    assert menu_titles(main_window) == ['&Plik', '&Edycja', 'P&arametry', 'A&nalizy', 'E&ksport', '&Widok']


def test_every_action_is_in_exactly_one_menu(main_window):
    panel = main_window.experiment_panel
    in_menus = [a for menu in main_window.menus.values() for a in menu.actions() if not a.isSeparator()]
    for name in ALL_ACTIONS:
        action = getattr(panel, name)
        assert in_menus.count(action) == 1, name
    assert in_menus.count(main_window.action_toggle_bottom) == 1         # Widok
    backup = main_window.session_backup                                   # Plik: automatic copies
    assert in_menus.count(backup.action_restore) == 1 and in_menus.count(backup.action_enabled) == 1
    theme_menu = [a for a in main_window.menus['&Widok'].actions() if a.menu() is not None]
    assert [a.text() for a in theme_menu] == ['&Motyw']                     # Widok → Motyw
    assert len(in_menus) == len(ALL_ACTIONS) + 3 + 1


def test_one_toolbar_with_text_and_menu_buttons(main_window):
    # toolbars of the window itself; the plot has its own (matplotlib) toolbar inside the plot area
    from PyQt5.QtCore import Qt
    toolbars = [t for t in main_window.findChildren(QToolBar)
                if main_window.toolBarArea(t) != Qt.ToolBarArea.NoToolBarArea]
    assert len(toolbars) == 1
    buttons = {b.text(): b for b in toolbars[0].findChildren(QToolButton) if b.menu()}
    assert set(buttons) == {'Analizy', 'Eksport'}
    assert buttons['Analizy'].menu() is main_window.menus['A&nalizy']
    texts = [a.iconText() for a in toolbars[0].actions() if not a.isSeparator() and a.iconText()]
    assert {'Wczytaj', 'Folder', 'Parametry', 'ECSA'} <= set(texts)
    # Mini Origin has no separate button: it is in Analizy and in the context menus
    assert main_window.experiment_panel.action_mini_origin not in toolbars[0].actions()


def test_mini_origin_entries(main_window, monkeypatch):
    """Analizy menu (also from the toolbar button), Alt+5, and the sample and measurement context menus."""
    import gui.analyses.mini_origin
    from PyQt5.QtGui import QKeySequence
    from PyQt5.QtWidgets import QMenu
    opened = []

    class FakeDialog:
        def __init__(self, objects, manager=None, parent=None):
            opened.append(objects)

        def exec(self):
            return 0
    monkeypatch.setattr(gui.analyses.mini_origin, 'MiniOriginDialog', FakeDialog)
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_*.DTA')[:2])
    panel.select_all_experiments_globally()

    action = panel.action_mini_origin
    assert action in main_window.menus['A&nalizy'].actions()
    assert action.shortcut() == QKeySequence('Alt+5')
    action.trigger()

    samples = list(panel.manager.samples.values())
    for build, objects in [(panel._build_sample_menu, samples),
                           (panel._build_experiment_menu, panel.get_selected_experiments())]:
        assert objects
        menu = QMenu()
        build(menu, objects)
        entry = next(a for a in menu.actions() if a.text() == 'Mini Origin…')
        entry.trigger()
    assert len(opened) == 3 and all(opened)


def test_every_action_has_a_tooltip_or_is_self_explaining(main_window):
    panel = main_window.experiment_panel
    for name in ['action_load_files', 'action_open_area_dialog', 'action_set_ecsa', 'action_double_layer',
                 'action_mini_origin', 'action_save_excel_summary']:
        action: QAction = getattr(panel, name)
        assert action.toolTip() and action.toolTip() != action.text().replace('&', ''), name


def test_mean_menu_entry_opens_mean_calculator(main_window, monkeypatch):
    import gui.analyses.mean_calculator
    opened = []
    monkeypatch.setattr(gui.analyses.mean_calculator, 'MeanCalculator', lambda parent, exps: opened.append(exps))
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_*.DTA')[:2])
    panel.select_all_experiments_globally()
    panel.action_mean.trigger()
    assert len(opened) == 1 and len(opened[0]) == 2


def test_mean_without_selection_says_what_to_do(main_window, messages):
    main_window.experiment_panel.action_mean.trigger()
    assert any(title == 'Brak zaznaczenia' for _, title, _ in messages)


def test_polish_qt_translation_installs(qapp):
    import main_app
    from PyQt5.QtWidgets import QApplication
    translators = main_app.install_translations(qapp)
    try:
        assert translators, 'qtbase_pl.qm not found'
        assert QApplication.translate('QPlatformTheme', '&Yes') == '&Tak'
    finally:
        for t in translators:
            qapp.removeTranslator(t)
