import sys
from pathlib import Path
from PyQt5.QtWidgets import (QTreeWidget, QWidget, QLayout, QPushButton, QHBoxLayout, 
                             QVBoxLayout, QTreeView, QFileDialog, QMessageBox, 
                             QAbstractItemView, QDialog, QLabel, 
                             QFormLayout, QDialogButtonBox, QTableView,
                             QComboBox, QMenu, QTextBrowser, QShortcut, QInputDialog, QDoubleSpinBox, QLineEdit)
from PyQt5.QtGui import QStandardItemModel, QStandardItem, QColor, QIcon, QKeySequence, QBrush
from PyQt5.QtCore import Qt, QAbstractTableModel, QItemSelection, QItemSelectionModel, QPersistentModelIndex, pyqtSignal, QModelIndex

from core import ExperimentLoader, ExperimentManager, Experiment
from gui.widgets.gui_functions import open_file_in_system_editor, open_folder_in_explorer
from gui.widgets.gui_functions import load_data, load_files, load_folder
from gui.dialogs.parameters_dialog import AreaDialogBox, AreaDialog
from gui.configuration.config import icon_path
from core.experiments.sample import Sample
from gui.widgets.small_widgets import TreeFilterProxyModel, SelectorWithSample
from core.experiments import LinearVoltammetry
from gui.plotting_area import ChronopointCanvas
from numpy import gradient
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from scipy.stats import linregress
from .tafel import TafelCoreWidget
from core.experiments import Chronoamperometry
from core import analysis_manager

class ChronopointsCoreWidget(TafelCoreWidget):
    def __init__(self, manager, parent):
        super().__init__(manager, parent, canvas_type = ChronopointCanvas)
        self.canvas: ChronopointCanvas
        self.stored_points = []
        self.default_analysis_prefix = 'Chronop'

    INSTRUCTION = 'kliknij punkt na wykresie; Enter = zatwierdź i dalej, Esc = przerwij'

    
    def _bootstrap_data(self, selected_indices):
        return super()._bootstrap_data(selected_indices, Chronoamperometry)
    
    def get_data_from_experiment(self, experiment:Chronoamperometry):
        self.current_experiment = experiment
        self.current_x, self.current_y = experiment.get_xy_data(0)
        self.current_Ru = experiment.Ru
        self.current_potential = experiment.potential
        self.current_geometrical_area = experiment.geometrical_area

    def plot_on_canvas(self):
        self.canvas.plot_chrono(self.current_x, self.current_y, getattr(self, 'current_experiment', None))
        self.canvas.set_Ru_and_potential_and_area(self.current_Ru, self.current_potential, self.current_geometrical_area)
    
    def create_analysis(self):
        from core.experiments.analysis import ChronopointAnalysis

        if not self.data:
            return

        # Matches ChronopointCanvas.get_data(); E_iR is NaN for experiments without Ru
        columns = ['T [s]', 'E vs RHE [V]', 'E_iR vs RHE [V]', 'J_GEO [A/cm2]']

        data_to_add = self.make_row_multiindex(self.data, columns = columns) 
        data = {'Chronopoints': data_to_add}
        name = analysis_manager.ask_for_analysis_name(self.default_analysis_prefix)
        if name:
            from core.experiments.analysis import describe_sources
            metadata = {'parameters': {'picked_times_s': [row[0] for row in self.data]},
                        'sources': describe_sources([exp for _, _, exp in self.experiment_queue])}
            analysis = ChronopointAnalysis(name = name, experiments = self.experiments, data = data,
                                           metadata = metadata)
            analysis_manager.add_analysis(analysis)



class ChronopointsAnalysisWindow(QDialog):

    def __init__(self, selected_indices, parent=None, manager=None):
        super().__init__(parent)
        self.setWindowTitle("Analiza chronopunktów")
        from gui.analysis_frame import fit_to_screen
        fit_to_screen(self, 1400, 760)
        
        self.manager = manager
        
        # 1. Wstępne ładowanie i procesowanie surowych danych
        self.selector = SelectorWithSample(selected_indices)
        self.chronop_analyzer = ChronopointsCoreWidget(manager = manager, parent = None)
        self.selector.flat_list_signal.connect(self.chronop_analyzer.set_experiments)
        # self.selector.item_changed.connect(self.tafel_analyzer.set_experiments)

        # Struktury do obsługi kolejki
        self.experiment_queue = []
        self.current_exp_index = 0
        self.analysis_results = {} # Tu zapiszemy wyniki dopasowań Tafel dla potomnych


        self._bootstrap_data(selected_indices)
        from gui.dialogs.area_warning import AreaWarning
        self.area_warning = AreaWarning(selected_indices)   # only a message, the calculation is unchanged
        self.build_ui()

    def _bootstrap_data(self, selected_indices):
        """Wstępne ładowanie i procesowanie danych na bazie zaznaczonych indeksów."""
        # This window analyses chronoamperometry (it used to prepare LSV experiments by mistake,
        # so unprocessed chronoamperometry files could not be shown)
        for sample, experiments in selected_indices.items():
            for experiment in experiments:
                if isinstance(experiment, Chronoamperometry):
                    if not hasattr(experiment, "data_list"):
                        experiment.load_all()
                    if not hasattr(experiment, 'processed_data'):
                        experiment.process_data()

    def save_plot(self):
        from gui.save_plot import save_figure
        return save_figure(self, self.chronop_analyzer.canvas)

    def build_ui(self):

        from gui.analysis_frame import analysis_layout, ButtonRow
        self.save_plot_btn = QPushButton('Zapisz wykres…')
        self.save_plot_btn.setToolTip('PNG 300 DPI, PDF lub SVG, w rozmiarze z ekranu albo w cm')
        self.save_plot_btn.clicked.connect(self.save_plot)
        self.buttons = ButtonRow(self, primary=[self.chronop_analyzer.plot_btn], secondary=[self.save_plot_btn])
        analysis_layout(self, self.selector, self.chronop_analyzer, top=[self.area_warning], buttons=self.buttons)

    
