from PyQt5.QtWidgets import QTableView, QHBoxLayout, QVBoxLayout, QPushButton, QDialog, QMessageBox, QLabel
from PyQt5.QtGui import QStandardItem, QStandardItemModel
from PyQt5.QtCore import Qt

from core.experiments import Experiment, EIS
from core import analysis_manager
from core.experiments.analysis import MeanAnalysis
from core.functions.mean_curves import mean_curves


class MeanCalculator(QDialog):
    """
    Mean curve of the checked experiments (curve 0 of each).

    The curves are interpolated linearly onto a common X grid, branch by branch, only within the
    X range covered by all curves (see core.functions.mean_curves). EIS is not supported, because
    its X (Z') is not a controlled variable.
    """

    def __init__(self, parent = None, experiments = None):
        super().__init__(parent)

        self.default_analysis_prefix = 'Mean Curve'
        self.setWindowTitle('Krzywa średnia')
        self.table = QTableView()
        self.model = QStandardItemModel()
        self.model.setHorizontalHeaderLabels(['Pomiar', 'Użyj'])
        self.table.setModel(self.model)

        self.summary = None
        self.interpolated = None

        self.populate(experiments = experiments or [])
        self.build_ui()
        self.exec()

    def build_ui(self):
        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        main_layout.addWidget(QLabel('Uśredniana jest krzywa 0 każdego zaznaczonego pomiaru, na wspólnej siatce X,\n'
                                     'gałąź po gałęzi, tylko tam, gdzie wszystkie krzywe się pokrywają (bez ekstrapolacji).'))
        main_layout.addWidget(self.table)

        # Common frame: one row of buttons at the bottom, the calculation highlighted
        from gui.analyses.analysis_frame import ButtonRow
        calculate_button = QPushButton('Oblicz średnią')
        calculate_button.clicked.connect(self.calculate_mean)
        self.buttons = ButtonRow(self, primary=[calculate_button])
        main_layout.addLayout(self.buttons)

        self.table.setColumnWidth(0, 400)
        self.table.setColumnWidth(1, 40)
        from gui.analyses.analysis_frame import fit_to_screen
        fit_to_screen(self, 600, 450)
        self.table.horizontalHeader().setStretchLastSection(True)

    def populate(self, experiments: list[Experiment]):
        for experiment in experiments:
            name_item = QStandardItem(experiment.file_name)
            name_item.setData(experiment, Qt.UserRole)
            name_item.setEditable(False)

            use_item = QStandardItem('')
            use_item.setCheckable(True)
            use_item.setCheckState(Qt.CheckState.Checked)
            use_item.setTextAlignment(Qt.AlignHCenter)

            self.model.appendRow([name_item, use_item])

    def get_selected_experiments(self) -> list[Experiment]:
        selected = []
        for row in range(self.model.rowCount()):
            use_item = self.model.item(row, 1)
            if use_item and use_item.checkState() == Qt.CheckState.Checked:
                selected.append(self.model.item(row, 0).data(Qt.UserRole))
        return selected

    def calculate_mean(self):
        experiments = self.get_selected_experiments()
        if not experiments:
            QMessageBox.information(self, 'Zaznacz krzywe', 'Zaznacz co najmniej jeden pomiar.')
            return

        eis = [e.file_name for e in experiments if isinstance(e, EIS)]
        if eis:
            QMessageBox.information(
                self, 'EIS nie jest obsługiwane',
                'Uśrednianie nie działa dla EIS: na wykresie Nyquista X to Z\', które nie jest '
                'zmienną sterowaną, więc krzywych nie da się przenieść na wspólną siatkę X.\n\n'
                'Odznacz te pomiary:\n' + '\n'.join(eis))
            return

        curves, names, x_names, y_names = [], [], set(), set()
        for experiment in experiments:
            if not experiment.isProcessed:
                experiment.process_data()
            x, y = experiment.get_xy_data(0)
            curves.append((x.to_numpy(), y.to_numpy()))
            names.append(f'{experiment.file_name} (id {experiment.id})')
            x_names.add(x.name)
            y_names.add(y.name)

        if len(x_names) > 1 or len(y_names) > 1:
            QMessageBox.information(
                self, 'Różne wielkości',
                'Zaznaczone pomiary nie mają tych samych wielkości X i Y, więc nie da się ich uśrednić '
                '(np. jeden ma potencjał z korekcją iR albo ustawioną powierzchnię, a inny nie):\n\n'
                f'X: {", ".join(sorted(x_names))}\nY: {", ".join(sorted(y_names))}')
            return
        x_name, y_name = x_names.pop(), y_names.pop()

        try:
            summary, interpolated, notes = mean_curves(curves, names, x_name=x_name, y_name=y_name)
        except ValueError as error:
            QMessageBox.information(self, 'Nie można uśrednić', str(error))
            return

        self.summary, self.interpolated = summary, interpolated

        if notes:
            QMessageBox.information(self, 'Pominięto część gałęzi', '\n'.join(notes))
        if len(curves) == 1:
            QMessageBox.information(self, 'Jedna krzywa',
                                    'Uśredniono tylko jedną krzywą: odchylenie standardowe jest nieokreślone (NaN).')

        name = analysis_manager.ask_for_analysis_name(self.default_analysis_prefix)
        if name:
            from core.experiments.analysis import describe_sources
            metadata = {'parameters': {'curve': 0, 'x': x_name, 'y': y_name},
                        'sources': describe_sources(experiments)}
            analysis = MeanAnalysis(name = name,
                                    # short keys: they become Excel sheet names (max 31 characters)
                                    data = {'Mean': summary, 'Interpolated': interpolated},
                                    metadata = metadata)
            analysis_manager.add_analysis(analysis)
