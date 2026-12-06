from contextlib import contextmanager
from PyQt5.QtWidgets import QDialog, QHBoxLayout, QVBoxLayout, QPushButton, QComboBox, QLabel, QGroupBox, QLineEdit, QShortcut, QVBoxLayout, QMessageBox
from PyQt5.QtGui import QIcon, QKeySequence
from PyQt5.QtCore import Qt
from core.experiments import Voltammetry, LinearVoltammetry
from gui.small_widgets import TreeSelectorWithCheckboxes, SimpleDoubleSpinBox, Selector, SelectorWithSample
from gui.plotting_area import DoubleLayerCanvas
from core.functions.functions import calc_closest_value, convert_to_overpotential_scale
import matplotlib.cm as cm
from core.experiments.sample import Sample
from core.experiments import Experiment 
import pandas as pd
from core.experiments.analysis import OverpotentialAnalysis
from core import ExperimentManager, analysis_manager


def density_hint(text: str) -> str:
    """A current density typed in A/cm², shown with a readable prefix ("= −10 mA/cm²")."""
    from gui.plot_units import with_prefix
    try:
        return '= ' + with_prefix(float(text), 'A/cm²')
    except ValueError:
        return ''


class OverpotentialsWindow(QDialog):
    def __init__(self, sample_dict:dict[Sample, list[Experiment]], parent = None, manager:ExperimentManager = None):
        super().__init__(parent)
        
        self.default_analysis_prefix = 'Overpotential'

        self.setWindowTitle('Nadpotencjały')
        self.manager = manager
        self.current_density_label = QLabel('Gęstość prądu [A/cm²]')
        line_edit_layout = QHBoxLayout()
        self.line_edit = QLineEdit()
        self.unit_combobox = QComboBox()
        line_edit_layout.addWidget(self.line_edit)
        line_edit_layout.addWidget(self.unit_combobox)

        self.bootstrap_data(sample_dict)
        self.selector = SelectorWithSample(sample_dict)
        from gui.area_warning import AreaWarning
        self.area_warning = AreaWarning(sample_dict)      # only a message, the calculation is unchanged

        # Since we go to A/cm2, we have to divide by 1000 or multiply by 0.001
        units = [
            ('A/cm²', 1.0),
            ('mA/cm²', 0.001),
            ('µA/cm²', 0.000001)
        ]

        for text, multiplier in units:
            self.unit_combobox.addItem(text, multiplier)
        self.unit_combobox.setCurrentText('mA/cm²')


        self.addCurrents = QPushButton('Dodaj')
        self.addCurrents.clicked.connect(self.strip)
        self.line_edit.returnPressed.connect(self.strip)
        self.reset_btn = QPushButton('Wyczyść listę')
        self.reset_btn.clicked.connect(self.reset)
        self.reset_btn.setAutoDefault(False)
        self.reset_btn.setDefault(False)


        reference_potentials = [('RHE', 0),
                                ('OER', 1.23),
                                ('Własny', 0)]

        self.reference_potentials = QComboBox()
        for name, potential in reference_potentials:
            self.reference_potentials.addItem(name, potential)

        self.reference_potential_line_edit = SimpleDoubleSpinBox(0)
        self.reference_potential_line_edit.setEnabled(False)

        self.reference_potentials.currentTextChanged.connect(self.update_reference_potential)
        self.densities = []
        self.density_hints = []
        self.calculate_btn = QPushButton('Oblicz nadpotencjały')
        self.calculate_btn.clicked.connect(self.calculate_overpotentials)
        self.setup_gui()

    def update_reference_potential(self):
        current_text = self.reference_potentials.currentText()
        if current_text == 'Własny':
            self.reference_potential_line_edit.setEnabled(True)
        else:
            self.reference_potential_line_edit.setEnabled(False)
            self.reference_potential_line_edit.setValue(self.reference_potentials.currentData())

    def setup_gui(self):
        
        reference_potentials_labels_layout = QHBoxLayout()
        reference_potentials_labels_layout.addWidget(QLabel('Reakcja elektrodowa'))
        reference_potentials_labels_layout.addWidget(QLabel('Potencjał równowagowy reakcji [V]'))

        reference_potentials_layout = QHBoxLayout()
        reference_potentials_layout.addWidget(self.reference_potentials)
        reference_potentials_layout.addWidget(self.reference_potential_line_edit)

        current_densities_layout = QHBoxLayout()
        current_densities_layout.addWidget(QLabel('Gęstości prądu do dodania:'))
        current_densities_layout.addWidget(self.line_edit)
        current_densities_layout.addWidget(self.unit_combobox)
        current_densities_layout.addWidget(self.addCurrents)

        button_layout = QHBoxLayout()
        button_layout.addWidget(QLabel('Wybrane gęstości prądu [A/cm²]'))
        button_layout.addWidget(self.reset_btn)

        self.current_densities_layout = QVBoxLayout()        

        main_layout = QVBoxLayout()
        main_layout.addWidget(self.area_warning)
        main_layout.addWidget(self.selector)
        main_layout.addLayout(reference_potentials_labels_layout)
        main_layout.addLayout(reference_potentials_layout)
        main_layout.addLayout(current_densities_layout)
        main_layout.addLayout(button_layout)
        main_layout.addLayout(self.current_densities_layout)
        main_layout.addStretch()
        # Common frame: one row of buttons at the bottom, the calculation highlighted
        from gui.analysis_frame import ButtonRow, fit_to_screen
        self.buttons = ButtonRow(self, primary=[self.calculate_btn])
        main_layout.addLayout(self.buttons)

        self.setLayout(main_layout)
        fit_to_screen(self, 640, 560)
        self.line_edit.setFocus()

    def bootstrap_data(self, sample_dict):
        for sample, experiments in sample_dict.items():
            self.manager.are_processed(experiments)

    def calculate_overpotentials3(self):

        sample_experiments_dict = self.selector.get_experiments_to_analysis()
        point_to_calc = [float(widget.text()) for widget in self.densities]

        for sample, experiments in sample_experiments_dict.items():

            data = {exp.file_name: exp.get_xy_data(0) for exp in experiments}
            
            test = []
            
            # x is potential, y is current density
            for (x, y) in data.values():

                #we want to calculate overpotential, so we search for x values!!!
                val = calc_closest_value(point_to_calc, y, x, 'first')
                test.append(val)
            df = pd.DataFrame(test, columns = point_to_calc, index = list(data.keys()))
            overpotentials_vs_reference = df - self.reference_potential_line_edit.value()
            print(overpotentials_vs_reference.mean(0))

            x = OverpotentialAnalysis(sample.sample_name, experiments= experiments, data = overpotentials_vs_reference)

    def calculate_overpotentials(self):
        sample_experiments_list = self.selector.get_flat_list()
        sample_experiments_dict = self.manager.construct_tree_with_cycles(sample_experiments_list)

        point_to_calc = [float(widget.text()) for widget, area_type in self.densities if area_type.currentText() == 'GEO']
        ecsa_to_calc = [float(widget.text()) for widget, area_type in self.densities if area_type.currentText() == 'ECSA']

        # Listy, w których zbierzemy dane z CAŁEGO folderu / wszystkich próbek
        all_rows_data = []
        multi_index_tuples = []

        for sample, cycle_dict in sample_experiments_dict.items():
            for cycle_num, experiments in cycle_dict.items():
                for exp in experiments:
                # Pobieramy dane eksperymentu
                    x, y = exp.get_xy_data(0)
                    # Liczymy zbliżone wartości dla zadanych prądów
                    val = calc_closest_value(point_to_calc, y, x, 'first')

                    # ECSA columns are always present; an experiment without ECSA gets NaN there,
                    # otherwise rows would have different lengths and building the table fails
                    if ecsa_to_calc:
                        x_ecsa, y_ecsa = exp.get_ecsa_xy_data(0)
                        if y_ecsa is not None:
                            val.extend(calc_closest_value(ecsa_to_calc, y_ecsa, x_ecsa, 'first'))
                        else:
                            val.extend([float('nan')] * len(ecsa_to_calc))
                    all_rows_data.append(val)

                    index_tuple = (sample.user_tag, sample.sample_name, f"Cycle {cycle_num}", exp.file_name)
                    multi_index_tuples.append(index_tuple)

        # Zabezpieczenie na wypadek, gdyby użytkownik nic nie zaznaczył
        if not all_rows_data:
            print("No experiments selected.")
            return

        # 1. Tworzymy obiekt MultiIndex z zebranych krotek
        m_index = pd.MultiIndex.from_tuples(
            multi_index_tuples, 
            names=['Tag', 'Sample', 'Cycle', 'Experiment']
        )
        geo_columns = [str(geo_density) + 'GEO' for geo_density in point_to_calc]
        ecsa_columns = [str(ecsa_density) + 'ECSA' for ecsa_density in ecsa_to_calc]
        all_columns = geo_columns + ecsa_columns
        # 2. Tworzymy JEDEN zbiorczy DataFrame dla całej analizy!
        full_df = pd.DataFrame(all_rows_data, columns=all_columns, index=m_index)
        full_df.columns.names = ['Parameter']
        
        # 3. Odejmujemy potencjał odniesienia (Pandas odejmie go automatycznie od każdej komórki)
        overpotentials_vs_reference = full_df - self.reference_potential_line_edit.value()
        data = {'Overpotentials': overpotentials_vs_reference}
        name = analysis_manager.ask_for_analysis_name(self.default_analysis_prefix)
        if name:
            from core.experiments.analysis import describe_sources
            metadata = {'parameters': {'reaction': self.reference_potentials.currentText(),
                                       'reaction_potential_V': self.reference_potential_line_edit.value(),
                                       'densities_A_cm2': [(float(widget.text()), area_type.currentText())
                                                           for widget, area_type in self.densities]},
                        'sources': describe_sources(sample_experiments_list)}
            overpotential_analysis = OverpotentialAnalysis(name = name, experiments = sample_experiments_dict,
                                                           data = data, metadata = metadata)
            analysis_manager.add_analysis(overpotential_analysis)

    def strip(self):
        
        data_string = self.line_edit.text()
        if data_string:
            data_string.strip()
            split_string = data_string.split()
            for density in split_string:
                try:
                    float_density = float(density)
                    float_density_in_amps = float_density * self.unit_combobox.currentData()
                except:
                    continue
                widget_to_add = QLineEdit(str(float_density_in_amps))
                type_widget = QComboBox()
                type_widget.addItem('GEO')
                type_widget.addItem('ECSA')

                # the list keeps the value in A/cm² (it is used by the calculation and in the column
                # names); the hint shows it in a readable unit, e.g. "= −10 mA/cm²"
                hint = QLabel()
                hint.setMinimumWidth(110)
                widget_to_add.textChanged.connect(lambda text, label=hint: label.setText(density_hint(text)))
                hint.setText(density_hint(widget_to_add.text()))

                chosen_current_densities_layout = QHBoxLayout() 
                chosen_current_densities_layout.addWidget(widget_to_add)
                chosen_current_densities_layout.addWidget(hint)
                chosen_current_densities_layout.addWidget(type_widget)
                self.density_hints.append(hint)

                self.densities.append((widget_to_add, type_widget))
                self.current_densities_layout.addLayout(chosen_current_densities_layout)
            
            self.line_edit.clear()

    def reset(self):

        for widget, type_widget in self.densities:
            widget.deleteLater()
            type_widget.deleteLater()
        for hint in self.density_hints:
            hint.deleteLater()
        self.density_hints.clear()

        # Each density row lives in its own QHBoxLayout inside current_densities_layout
        while self.current_densities_layout.count():
            item = self.current_densities_layout.takeAt(0)
            if item.layout() is not None:
                item.layout().deleteLater()

        self.densities.clear()

        # Line for user to check 
        #define a list (maybe in settings or sth) for user to select e.g. RHE is 0 V (but it moves with pH!)

        