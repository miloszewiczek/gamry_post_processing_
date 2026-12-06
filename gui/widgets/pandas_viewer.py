from PyQt5.QtWidgets import QLabel, QTableView, QComboBox, QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QAction, QToolButton
from PyQt5.QtCore import QAbstractTableModel, Qt, QModelIndex
from PyQt5.QtGui import QIcon
import pandas as pd

class PandasModel(QAbstractTableModel):
    def __init__(self, data: pd.DataFrame):
        super().__init__()
        self._data = data

    def rowCount(self, parent=None):
        return self._data.shape[0]

    def columnCount(self, parent=None):
        return self._data.shape[1]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if index.isValid():
            if role == Qt.ItemDataRole.DisplayRole:
                # Pobieramy wartość z DataFrame
                value = self._data.iloc[index.row(), index.column()]
                if isinstance(value, float):
                    if value > 1:
                        return f"{value:.2f}"
                    else:
                        return f"{value:.2g}"
                return str(value)
        return None

    def headerData(self, section, orientation, role):
        # Ustawienie nazw kolumn i numerów wierszy
        if role == Qt.ItemDataRole.DisplayRole:
            if orientation == Qt.Orientation.Horizontal:
                return str(self._data.columns[section])
            if orientation == Qt.Orientation.Vertical:
                return str(self._data.index[section])
        return None
    
    def insertColumn(self):
        self.beginInsertColumns(QModelIndex(), 0, 0)
        self._data.insert(0, 'New', None)
        self.endInsertColumns()

    def flags(self, index):

        if not index.isValid():
            return Qt.NoItemFlags
        
        item_flags = super().flags(index)
        return item_flags | Qt.ItemIsEditable
    
    def setData(self, index, value, role):

        if not index.isValid():
            return False
        if role == Qt.EditRole:
            cast_value = float(value)
            row, column = index.row(), index.column()
            self._data.iat[row, column] = cast_value

            self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.EditRole])
            return True


class AnalysisViewer(QDialog):
    def __init__(self, object_to_view, parent = None, parent_name = 'None', df_name = 'None'):
        super().__init__(parent)

        full_name = f"Analysis - {parent_name} - {df_name}"
        self.setWindowTitle(full_name)
        self.resize(800, 600)
        self.object_to_view = object_to_view

        main_layout = QVBoxLayout()

        # self.add_column_btn = QPushButton('Add Row!')
        from gui import theme
        self.action_group_by = QAction(theme.icon(":group.png"), "&Group by Cycle and Tag")
        self.action_group_by.triggered.connect(self.group_by)
        self.group_by_btn = QToolButton()
        self.group_by_btn.setDefaultAction(self.action_group_by)
        self.action_origin_export = QAction(theme.icon(":origin.ico"), "Export to &Origin")
        self.action_origin_export.triggered.connect(self.export_to_origin)

        self.to_origin_btn = QToolButton()
        self.to_origin_btn.setDefaultAction(self.action_origin_export)
        # Shown only where Origin export can work (Windows with originpro), hidden on macOS and Linux
        from gui.widgets.gui_functions import origin_available
        self.to_origin_btn.setVisible(origin_available())

        # 3. Opcjonalnie: ustawiasz rozmiar ikony, jeśli domyślny Ci nie odpowiada
        from PyQt5.QtCore import QSize
        self.to_origin_btn.setIconSize(QSize(16, 16))

        self.parent_name = parent_name
        self.df_name = df_name

        self.view = QTableView()
        self.update_table_data(object_to_view)

        toolbar_layout = QHBoxLayout()
        toolbar_layout.addWidget(self.group_by_btn)
        toolbar_layout.addWidget(self.to_origin_btn)


        main_layout.addLayout(toolbar_layout)
        main_layout.addWidget(self.view)
        self.setLayout(main_layout)
        self.exec()
    

    def update_table_data(self, object_to_view):
        
        # Sprawdzamy, czy to na pewno DataFrame (currentData może być None przy pustym combo)
        if object_to_view is not None:
            self.flat_object_to_view = object_to_view.reset_index()
            self.model = PandasModel(self.flat_object_to_view)
            self.view.setModel(self.model)

    def export_to_origin(self):
        # Imported here: originpro exists only on Windows with Origin installed, and a
        # module-level import would also be circular (core -> analysis_manager -> this file)
        try:
            from gui.integrations.origin_export import create_sheet, create_or_get_book
        except ImportError:
            from gui.widgets.gui_functions import show_origin_unavailable
            show_origin_unavailable(self)
            return
        book = create_or_get_book(self.parent_name)
        create_sheet(self.flat_object_to_view, workbook = book, sheet_name = self.df_name)

    def group_by(self):
        from core import analysis_manager
        from core.experiments.analysis import BaseAnalysis
        
        try:
            grouped = self.object_to_view.groupby(level = ['Tag','Cycle'])
            statistics = grouped.agg(['mean','std'])
            statistics.columns = statistics.columns.set_names('Statistic', level = -1)

            # add the option to have the data correspond
            self.update_table_data(object_to_view = statistics)
            new_anal = BaseAnalysis(data = statistics)
            analysis_manager.add_analysis(new_anal)
        except:
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.information(self, 'Ooopsie!', 'Sorry, the dataframe (data table) you provided is not supported yet!')
        

        

class DataPreviewDialog(QDialog):
    def __init__(self, experiment, parent=None):
        super().__init__(parent)

        
        self.setWindowTitle("Podgląd Danych Eksperymentu")
        self.resize(800, 600)
        
        self.experiment = experiment
        self.experiment.load_curves()
        self.experiment.process_data()

        layout = QVBoxLayout(self)
        
        # 1. UI Elements
        self.data_type_combobox = QComboBox()
        self.combobox = QComboBox()
        self.view = QTableView()
        
        layout.addWidget(QLabel("Typ danych:"))
        layout.addWidget(self.data_type_combobox)
        layout.addWidget(QLabel("Wybierz krzywą:"))
        layout.addWidget(self.combobox)
        layout.addWidget(self.view)

        # 2. Logika połączeń (Kaskada)
        # Kiedy zmienia się TYP -> aktualizuj LISTĘ KRZYWYCH
        self.data_type_combobox.currentIndexChanged.connect(self.update_curves_list)
        
        # Kiedy zmienia się KRZYWA -> aktualizuj TABELĘ
        self.combobox.currentIndexChanged.connect(self.update_table_data)

        # 3. Inicjalizacja danych
        data_dict = experiment.get_all_data()

        self.populate_types(data_dict)

    def populate_types(self, data_dict):
        # Blokujemy sygnały, żeby nie wywoływać update_table_data wielokrotnie przy czyszczeniu
        self.data_type_combobox.blockSignals(True)
        self.data_type_combobox.clear()
        
        for type_name, curves_list in data_dict.items():
            self.data_type_combobox.addItem(type_name, curves_list)
        
        self.data_type_combobox.blockSignals(False)
        
        # Ręcznie wywołujemy pierwszą aktualizację
        self.update_curves_list()

    def update_curves_list(self):
        self.combobox.blockSignals(True)
        self.combobox.clear()
        
        curves_list = self.data_type_combobox.currentData()
        if curves_list:
            for i, df in enumerate(curves_list):
                self.combobox.addItem(f"Krzywa {i+1}", df)
        
        self.combobox.blockSignals(False)
        # Po zmianie listy krzywych, odśwież tabelę pierwszą dostępną krzywą
        self.update_table_data()
            
    def update_table_data(self):
        selected_df = self.combobox.currentData()
        
        # Sprawdzamy, czy to na pewno DataFrame (currentData może być None przy pustym combo)
        if selected_df is not None:
            self.model = PandasModel(selected_df)
            self.view.setModel(self.model)