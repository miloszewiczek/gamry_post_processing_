"""Window with the list of analyses (moved unchanged from core/managers/analysis_manager.py)."""
import pandas as pd
from PyQt5.QtWidgets import QWidget, QTreeView, QPushButton, QVBoxLayout
from PyQt5.QtGui import QStandardItemModel, QStandardItem
from PyQt5.QtCore import Qt

from core.experiments.analysis import BaseAnalysis
from core.managers.analysis_manager import AnalysisManager, analysis_manager
from gui.widgets.pandas_viewer import AnalysisViewer


class AnalysisTreeModel(QStandardItemModel):
    def __init__(self, manager: AnalysisManager, parent = None):
        super().__init__(parent)


        self.manager = manager
        self.setHorizontalHeaderLabels(['Nazwa', 'Wartość'])

        # Registering the callback
        self.manager.register_on_added(self._handle_analysis_added)
        self.manager.register_on_cleared(self._handle_cleared)

        for analysis in self.manager.get_all():
            self._add_analysis_to_tree(analysis)

    def _handle_cleared(self):
        self.removeRows(0, self.rowCount())

    def _handle_analysis_added(self, analysis:BaseAnalysis):

        self._add_analysis_to_tree(analysis)

    def _add_analysis_to_tree(self, analysis:BaseAnalysis):

        root_item = QStandardItem(analysis.name)
        root_item.setData(analysis, Qt.ItemDataRole.UserRole)
        self.appendRow([root_item, QStandardItem("")])

        subitems = analysis.get_data()
        for key, value in subitems.items():
            subitem_name = QStandardItem(key)
            subitem_name.setData(value, Qt.ItemDataRole.UserRole)

            try:
                subitem_value = QStandardItem(value)
            except:
                subitem_value = QStandardItem(value.__class__.__name__)
            subitem_value.setData(value, Qt.ItemDataRole.UserRole)
            root_item.appendRow([subitem_name, subitem_value])



class AnalysisWindow(QWidget):

    def __init__(self, manager=None):
        super().__init__()

        self.analysis_manager = analysis_manager
        self.manager = manager          # the experiment manager: samples and tags for the Excel headers
        self.tree_view = QTreeView()
        self.model = AnalysisTreeModel(self.analysis_manager)
        self.tree_view.setModel(self.model)
        self.tree_view.doubleClicked.connect(self._on_double_clicked)

        self.build_ui()

    def build_ui(self):

        main_layout = QVBoxLayout()
        main_layout.addWidget(self.tree_view)

        save_btn = QPushButton('Zapisz analizy…')
        save_btn.setToolTip('Zapisz wyniki analiz do pliku Excel')
        save_btn.clicked.connect(self.save_analyses)

        main_layout.addWidget(save_btn)
        self.setLayout(main_layout)

    def save_analyses(self):
        """All analyses to one Excel file (gui/excel_export.py): asks where, and before overwriting."""
        from gui.excel_export import save_analyses
        return save_analyses(self, self.analysis_manager.get_all(), self.manager)

    def _on_double_clicked(self, index):

        if index.column() != 0:
            index = index.siblingAtColumn(0)

        # name of the whole analysis
        if index.parent().isValid():
            parent_name = index.parent().data(Qt.DisplayRole)
        else:
            parent_name = ''

        identity = index.data(Qt.UserRole)

        #name of the dataframe e.g. Chronopoints - it's fixed for a given analysis type
        object_name = index.data(Qt.DisplayRole)

        self.handle_object(identity, parent_name, object_name)


    def handle_object(self, object, parent_name, object_name):

        match object:

            case str() | int():
                pass                    # a single value: nothing more to show
            case pd.DataFrame():
                x = AnalysisViewer(object, parent_name = parent_name, df_name = object_name)
