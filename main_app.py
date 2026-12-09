from core import ExperimentLoader, ExperimentManager, analysis_manager
from gui.experiment_panel import ExperimentPanel
from gui.plots.plotting_area import PlottingArea, PlotManagerPanel
from core.experiments import *
from PyQt5.QtWidgets import (QApplication, QMainWindow, QSplitter, QTabWidget, QToolBar, QToolButton, QAction,
                             QActionGroup)
from PyQt5.QtCore import Qt, QCoreApplication, QLibraryInfo, QSize, QTranslator
from sys import argv
import sys
import traceback
from gui.configuration.config import defaults
from gui.analyses.analysis_window import AnalysisWindow
from gui.dialogs.measurement_details import MeasurementDetails
from gui import theme

# Ustawiamy metadane aplikacji raz na samym początku


class MainToolbar(QToolBar):
    """The single toolbar of the main window (formerly gui/toolbar.py); it can be moved."""
    def __init__(self, title, parent = None):
        super().__init__(title, parent)
        self.setMovable(True)


class MainWindow(QMainWindow):
    def __init__(self, args_list):
        super().__init__()

        
        self.loader = ExperimentLoader()
        if ('-testing' in args_list) or ('-t' in args_list):
            self.manager = ExperimentManager(self.loader.load_testing(5))
        else:
            self.manager = ExperimentManager()        


        self.analysis_manager = analysis_manager

        self.setWindowTitle('Gamry Processer')
        self.setMinimumHeight(700)
        self.setMinimumWidth(700)

        self.analysis_window = AnalysisWindow(self.manager)
        self.experiment_panel = ExperimentPanel(self.loader, self.manager, self.analysis_manager)
        self.toolbar = MainToolbar("Pasek narzędzi", self)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.toolbar)

        self.draw_panel = PlottingArea()
        self.plot_manager = PlotManagerPanel()
        self.details = MeasurementDetails()
        self.experiment_panel.plotRequested.connect(self.plot_manager.add_plots)
        self.plot_manager.plotsUpdated.connect(self.draw_panel.Canvas.plot_experiments)
        self.draw_panel.Canvas.plotStatus.connect(self.plot_manager.mark_skipped)

        # Layout B: the measurement list on the left; on the right the plot on top and,
        # below it, tabs in a panel that can be made smaller or hidden
        self.bottom_tabs = QTabWidget()
        self.bottom_tabs.addTab(self.plot_manager, 'Krzywe na wykresie')
        self.bottom_tabs.addTab(self.analysis_window, 'Wyniki analiz')
        self.bottom_tabs.addTab(self.details, 'Szczegóły pomiaru')

        self.right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.right_splitter.addWidget(self.draw_panel)
        self.right_splitter.addWidget(self.bottom_tabs)
        self.right_splitter.setCollapsible(0, False)
        self.right_splitter.setCollapsible(1, True)
        self.right_splitter.setStretchFactor(0, 1)
        self.right_splitter.setStretchFactor(1, 0)

        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.main_splitter.addWidget(self.experiment_panel)
        self.main_splitter.addWidget(self.right_splitter)
        self.main_splitter.setCollapsible(0, False)
        self.main_splitter.setCollapsible(1, False)
        self.main_splitter.setStretchFactor(0, 0)
        self.main_splitter.setStretchFactor(1, 1)
        self.setCentralWidget(self.main_splitter)

        # Automatic copies of the session (gui/session_backup.py); they only start working when
        # the program is really started (start() in __main__), not when tests create a window
        from gui.session_backup import SessionBackup
        self.session_backup = SessionBackup(self)

        self._build_menus_and_toolbar()
        self._fit_to_screen()
        self.main_splitter.setSizes([440, self.width() - 440])
        self._bottom_height = 230
        self.right_splitter.setSizes([max(self.height() - 330, 300), self._bottom_height])
        self.right_splitter.splitterMoved.connect(self._sync_bottom_panel_action)

        self.experiment_panel.tree_view.selectionModel().selectionChanged.connect(self.show_selection_details)
        # New parameters: redraw, so the axes and values follow the data (e.g. I → j_GEO)
        self.experiment_panel.parametersChanged.connect(self.plot_manager.update_canvas)
        self.experiment_panel.parametersChanged.connect(self.show_selection_details)

        # for testing
        for sample in self.manager.samples.values():
            self.experiment_panel.refresh_sample_in_model(sample)

        self.draw_panel.btn.clicked.connect(self.handle_plotting)


    def handle_plotting(self):
        current_exps = self.experiment_panel.get_selected_experiments()
        if current_exps:
            self.plot_manager.add_plots(current_exps)


    def _build_menus_and_toolbar(self):
        """Menu bar and the single toolbar, from the layout defined by the experiment panel."""
        self.menus = {}
        for title, actions in self.experiment_panel.menu_layout():
            menu = self.menuBar().addMenu(title)
            for act in actions:
                if act is None:
                    menu.addSeparator()
                else:
                    menu.addAction(act)
            self.menus[title] = menu

        self.toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toolbar.setIconSize(QSize(18, 18))              # line icons (gui/theme.py)
        for item in self.experiment_panel.toolbar_layout():
            if item is None:
                self.toolbar.addSeparator()
            elif isinstance(item, str):
                # A button that opens one of the menus, e.g. "Analizy ▾"
                menu = self.menus[item]
                button = QToolButton(self.toolbar)
                button.setText(item.replace('&', ''))
                name = f"menu:{item.replace('&', '')}"           # its own icon, else the first action's
                button.setIcon(theme.icon(name) if name in theme.ICONS
                               else next(a.icon() for a in menu.actions() if not a.isSeparator()))
                button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
                button.setMenu(menu)
                button.setToolTip(f"Menu {item.replace('&', '')}")
                self.toolbar.addWidget(button)
            else:
                self.toolbar.addAction(item)

        # Plik: automatic copies of the session
        file_menu = self.menus['&Plik']
        file_menu.addSeparator()
        file_menu.addAction(self.session_backup.action_restore)
        file_menu.addAction(self.session_backup.action_enabled)

        # Widok: show or hide the bottom panel (curves, analysis results, measurement details)
        self.action_toggle_bottom = QAction('&Dolny panel (krzywe, analizy, szczegóły)', self)
        self.action_toggle_bottom.setCheckable(True)
        self.action_toggle_bottom.setChecked(True)
        self.action_toggle_bottom.setShortcut('Ctrl+J')
        self.action_toggle_bottom.setToolTip('Pokaż lub schowaj panel pod wykresem; można go też zmniejszyć, przeciągając krawędź')
        self.action_toggle_bottom.toggled.connect(self.set_bottom_panel_visible)
        self.menus['&Widok'] = self.menuBar().addMenu('&Widok')
        self.menus['&Widok'].addAction(self.action_toggle_bottom)

        # Widok → Motyw: light, dark or as the system; switched at once, remembered for the next start
        theme_menu = self.menus['&Widok'].addMenu('&Motyw')
        self.theme_actions = QActionGroup(self)
        self.theme_actions.setExclusive(True)
        for key, text in theme.MODES.items():
            action = QAction(text, self, checkable=True)
            action.setData(key)
            action.setChecked(key == theme.mode())
            self.theme_actions.addAction(action)
            theme_menu.addAction(action)
        self.theme_actions.triggered.connect(self.set_theme)

    def set_theme(self, action):
        theme.set_mode(action.data())
        theme.apply_theme(QApplication.instance())

    def _fit_to_screen(self):
        """Start at a size that fits the screen (e.g. MacBook Air), with room for the Dock."""
        screen = QApplication.primaryScreen()
        if screen is None:
            self.resize(1400, 860)
            return
        available = screen.availableGeometry()
        self.resize(min(1400, available.width() - 40), min(860, available.height() - 40))

    def bottom_panel_visible(self) -> bool:
        return self.right_splitter.sizes()[1] > 0

    def set_bottom_panel_visible(self, visible: bool):
        top, bottom = self.right_splitter.sizes()
        total = top + bottom
        if visible and bottom == 0:
            height = max(self._bottom_height, 120)
            self.right_splitter.setSizes([max(total - height, 200), height])
        elif not visible and bottom > 0:
            self._bottom_height = bottom          # remember the height the user set
            self.right_splitter.setSizes([total, 0])
        self._sync_bottom_panel_action()

    def _sync_bottom_panel_action(self, *args):
        """Keep the menu tick in step when the panel is dragged closed or open."""
        self.action_toggle_bottom.blockSignals(True)
        self.action_toggle_bottom.setChecked(self.bottom_panel_visible())
        self.action_toggle_bottom.blockSignals(False)

    def show_selection_details(self, *args):
        node_type, objects, _ = self.experiment_panel._get_business_objects_from_selection()
        self.details.show_selection(node_type, objects)


def install_translations(app):
    """Polish texts of Qt's own buttons and dialogs (Tak/Nie, Anuluj, ...)."""
    path = QLibraryInfo.location(QLibraryInfo.TranslationsPath)
    app._translators = []
    for name in ('qtbase_pl', 'qt_pl'):
        translator = QTranslator(app)
        if translator.load(name, path):
            app.installTranslator(translator)
            app._translators.append(translator)
    return app._translators


def handle_uncaught_exception(exc_type, exc_value, exc_traceback):
    """
    Show unhandled errors in a dialog instead of letting PyQt5 terminate the whole
    application (PyQt5 calls qFatal() on exceptions raised inside slots when no
    custom sys.excepthook is installed, which would lose all unsaved work).
    """
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return

    details = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    print(details, file=sys.stderr)

    # a copy of the session right away, in case the error is followed by a crash
    backup = getattr(handle_uncaught_exception, 'session_backup', None)
    if backup is not None:
        backup.save_after_error()

    try:
        from PyQt5.QtWidgets import QMessageBox
        box = QMessageBox(QApplication.activeWindow())
        box.setIcon(QMessageBox.Critical)
        box.setWindowTitle("Błąd")
        box.setText(f"Wystąpił nieoczekiwany błąd:\n{exc_type.__name__}: {exc_value}\n\n"
                    "Aplikacja działa dalej, ale ostatnia operacja mogła się nie wykonać.")
        box.setDetailedText(details)
        box.exec_()
    except Exception:
        # Never let the error handler itself crash the application
        pass


if __name__ == '__main__':

    sys.excepthook = handle_uncaught_exception

    QCoreApplication.setOrganizationName("MyChemistryLab")
    QCoreApplication.setApplicationName("ElectrodeAnalyzer")

    app = QApplication(argv)
    install_translations(app)
    theme.apply_theme(app)              # Widok → Motyw (light, dark or as the system)
    mainwindow = MainWindow(argv)
    mainwindow.show()
    # after a crash: "Przywrócić poprzednią sesję?"; then copies every few minutes and after analyses
    mainwindow.session_backup.start()
    handle_uncaught_exception.session_backup = mainwindow.session_backup
    app.aboutToQuit.connect(mainwindow.session_backup.stop)
    app.exec_()



