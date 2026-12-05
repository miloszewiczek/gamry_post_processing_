from core import ExperimentLoader, ExperimentManager, analysis_manager
from gui.experiment_panel import ExperimentPanel
from gui.plotting_area import PlottingArea, PlotManagerPanel
from gui.toolbar import MainToolbar
from core.experiments import *
from PyQt5.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QSplitter, QToolButton
from PyQt5.QtCore import Qt, QCoreApplication, QLibraryInfo, QTranslator
from sys import argv
import sys
import traceback
from gui.configuration.config import defaults
from gui.analysis_window import AnalysisWindow

# Ustawiamy metadane aplikacji raz na samym początku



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

        tmp_Qwidget = QWidget()
        myLayout = QHBoxLayout()
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        self.analysis_window = AnalysisWindow()
        self.experiment_panel = ExperimentPanel(self.loader, self.manager, self.analysis_manager)
        self.toolbar = MainToolbar("Pasek narzędzi", self)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.toolbar)
        self._build_menus_and_toolbar()


        self.draw_panel = PlottingArea()
        self.plot_manager = PlotManagerPanel()
        self.experiment_panel.plotRequested.connect(self.plot_manager.add_plots)
        self.plot_manager.plotsUpdated.connect(self.draw_panel.Canvas.plot_experiments)
        
        splitter.addWidget(self.experiment_panel)
        splitter.addWidget(self.draw_panel)
        splitter.addWidget(self.plot_manager)
        splitter.addWidget(self.analysis_window)

        splitter.setSizes([600, 600, 300, 300])

        myLayout.addWidget(splitter)
        tmp_Qwidget.setLayout(myLayout)
        self.setCentralWidget(tmp_Qwidget)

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
        for item in self.experiment_panel.toolbar_layout():
            if item is None:
                self.toolbar.addSeparator()
            elif isinstance(item, str):
                # A button that opens one of the menus, e.g. "Analizy ▾"
                menu = self.menus[item]
                button = QToolButton(self.toolbar)
                button.setText(item.replace('&', ''))
                button.setIcon(next(a.icon() for a in menu.actions() if not a.isSeparator()))
                button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
                button.setMenu(menu)
                button.setToolTip(f"Menu {item.replace('&', '')}")
                self.toolbar.addWidget(button)
            else:
                self.toolbar.addAction(item)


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
    mainwindow = MainWindow(argv)
    mainwindow.show()
    app.exec_()



