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
        self.setWindowTitle('Mean curve')
        self.table = QTableView()
        self.model = QStandardItemModel()
        self.model.setHorizontalHeaderLabels(['Experiment', 'Use'])
        self.table.setModel(self.model)

        self.summary = None
        self.interpolated = None

        self.populate(experiments = experiments or [])
        self.build_ui()
        self.exec()

    def build_ui(self):
        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        main_layout.addWidget(QLabel('Curve 0 of each checked experiment is averaged on a common X grid,\n'
                                     'branch by branch, only where all curves overlap (no extrapolation).'))
        main_layout.addWidget(self.table)

        # Common frame: one row of buttons at the bottom, the calculation highlighted
        from gui.analysis_frame import ButtonRow
        calculate_button = QPushButton('Calculate mean')
        calculate_button.clicked.connect(self.calculate_mean)
        self.buttons = ButtonRow(self, primary=[calculate_button])
        main_layout.addLayout(self.buttons)

        self.table.setColumnWidth(0, 400)
        self.table.setColumnWidth(1, 40)
        from gui.analysis_frame import fit_to_screen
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
            QMessageBox.information(self, 'Select curves', 'Please check at least one experiment.')
            return

        eis = [e.file_name for e in experiments if isinstance(e, EIS)]
        if eis:
            QMessageBox.information(
                self, 'EIS not supported',
                'Averaging is not available for EIS: on a Nyquist plot X is Z\', which is not a '
                'controlled variable, so curves cannot be interpolated onto a common X grid.\n\n'
                'Uncheck these experiments:\n' + '\n'.join(eis))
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
                self, 'Different quantities',
                'The checked experiments do not use the same X and Y quantities, so they cannot be '
                'averaged (e.g. one has iR-corrected potential or a set area, another does not):\n\n'
                f'X: {", ".join(sorted(x_names))}\nY: {", ".join(sorted(y_names))}')
            return
        x_name, y_name = x_names.pop(), y_names.pop()

        try:
            summary, interpolated, notes = mean_curves(curves, names, x_name=x_name, y_name=y_name)
        except ValueError as error:
            QMessageBox.information(self, 'Cannot average', str(error))
            return

        self.summary, self.interpolated = summary, interpolated

        if notes:
            QMessageBox.information(self, 'Some branches skipped', '\n'.join(notes))
        if len(curves) == 1:
            QMessageBox.information(self, 'Single curve',
                                    'Only one curve was averaged: the standard deviation is undefined (NaN).')

        name = analysis_manager.ask_for_analysis_name(self.default_analysis_prefix)
        if name:
            analysis = MeanAnalysis(name = name,
                                    # short keys: they become Excel sheet names (max 31 characters)
                                    data = {'Mean': summary, 'Interpolated': interpolated})
            analysis_manager.add_analysis(analysis)
