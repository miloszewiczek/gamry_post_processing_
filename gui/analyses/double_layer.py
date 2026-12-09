import os
from contextlib import contextmanager
import numpy as np
import pandas as pd
import matplotlib.cm as cm

from PyQt5.QtWidgets import (
    QDialog, QHBoxLayout, QVBoxLayout, QPushButton, QComboBox, QLabel, QGroupBox, QWidget,
    QSplitter, QColorDialog, QInputDialog, QMessageBox, QFormLayout
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor

from core.experiments import ECSA
from gui.widgets.small_widgets import SimpleDoubleSpinBox, SelectorWithSample
from gui.plots.plotting_area import DoubleLayerCanvas
from core.functions.functions import calculate_ECSA_from_slope
from core import ExperimentManager, analysis_manager
from core.experiments.analysis import DoubleLayerAnalysis
from gui.analyses.tafel import TafelCoreWidget


class DoubleLayerDialog(QDialog):
    """Tradycyjne okno z drzewem wyboru dla użytkownika."""
    def __init__(self, selected_indices, manager=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pojemność warstwy podwójnej (CDL) i ECSA")
        from gui.analyses.analysis_frame import fit_to_screen, analysis_layout, ButtonRow, plain
        fit_to_screen(self, 1400, 800)
        
        # Komponenty
        self.selector = SelectorWithSample(selected_indices)
        self.analysis_widget = DoubleLayerCoreWidget(manager=manager)
        self.analysis_widget.analysis_done.connect(self.selector.mark_as_analyzed)
        
        # Widget-kontener dla lewego panelu (Selektora)
        left_widget = QWidget()
        left_panel = QVBoxLayout(left_widget)
        left_panel.setContentsMargins(0, 0, 0, 0)
        left_panel.addWidget(QLabel("<b>Wybierz pomiary:</b>"))
        left_panel.addWidget(self.selector)

        # Common frame: selector | analysis, one row of buttons at the bottom
        widget = self.analysis_widget
        # more room for the plots on a small screen: hide the list and the settings
        self.hide_panels_btn = QPushButton('Schowaj panele boczne')
        self.hide_panels_btn.setCheckable(True)
        self.hide_panels_btn.setToolTip('Chowa listę pomiarów i ustawienia, żeby wykresy były większe.\n'
                                        'Kliknij jeszcze raz, żeby je pokazać.')
        self.hide_panels_btn.toggled.connect(self.hide_side_panels)
        self.left_widget = left_widget
        self.buttons = ButtonRow(self, primary=[widget.save_analysis_btn],
                                 secondary=[plain(widget.export_excel_btn), plain(widget.export_img_btn),
                                            self.hide_panels_btn])
        analysis_layout(self, left_widget, widget, buttons=self.buttons, selector_width=250)
        
        # Łączenie sygnałów
        self.selector.flat_list_signal.connect(self.analysis_widget.set_experiments)
        self.selector.flat_list_signal.connect(self.analysis_widget.enable_next_analysis)

    def hide_side_panels(self, hidden: bool):
        self.left_widget.setVisible(not hidden)
        self.analysis_widget.control_scroll.setVisible(not hidden)
        self.hide_panels_btn.setText('Pokaż panele boczne' if hidden else 'Schowaj panele boczne')


class DoubleLayerCoreWidget(TafelCoreWidget):
    """
    Serce analizy CDL z zachowaną oryginalną strukturą obliczeń,
    wyborem koloru próbki, edycją czcionek (pt) pod Worda oraz eksportem do Excela/LabPlot.
    """
    analysis_done = pyqtSignal()
    
    def __init__(self, manager: ExperimentManager, parent=None):
        self.sample_colors = {}
        super().__init__(manager, parent, canvas_type=DoubleLayerCanvas)
        self.canvas.save_name = self.plot_file_name      # used by the "Zapisz wykres" toolbar button
        
        self.default_analysis_prefix = 'CDL'
        self.experiment_dict = {}
        self.fitting_data_list = []
        self.raw_data_list = []
        self.previous_selection = None

    def get_sample_color(self, sample, index=0):
        from gui.plots.plot_style import PALETTE
        default_palette = list(PALETTE)       # the same colours in every plot
        if sample not in self.sample_colors:
            self.sample_colors[sample] = default_palette[index % len(default_palette)]
        return self.sample_colors[sample]

    def choose_sample_colors(self):
        if not self.experiment_dict:
            return

        samples = list(self.experiment_dict.keys())
        sample_names = [getattr(s, 'sample_name', getattr(s, 'short_name', str(s))) for s in samples]
        
        chosen_name, ok = QInputDialog.getItem(
            self, "Wybierz próbkę", "Próbka do zmiany koloru:", sample_names, 0, False
        )
        if ok and chosen_name:
            idx = sample_names.index(chosen_name)
            sample = samples[idx]
            cur_color = self.get_sample_color(sample, idx)
            new_color = QColorDialog.getColor(QColor(cur_color), self, f"Kolor dla {chosen_name}")
            if new_color.isValid():
                self.sample_colors[sample] = new_color.name()
                self.replot_selected_curve()
                self.run_cdl_calculation()

    def setup_ui(self):
        from gui.widgets.small_widgets import Tracker

        self.track = Tracker(column_names=['Nazwa', 'Potencjał', 'Krzywa'],
                             column_widths=[50, 50, 50],
                             add_delete=True)

        self.potential_spinbox = SimpleDoubleSpinBox(0, None, minimum=-100000)   # also negative potentials
        self.curve_combobox = QComboBox()
        self.calculate_btn = QPushButton("Oblicz CDL")
        self.add_analysis_btn = QPushButton('Dodaj do tabeli')
        self.save_analysis_btn = QPushButton('Zapisz analizę')
        
        self.color_btn = QPushButton("Ustaw kolory próbek...")
        self.color_btn.clicked.connect(self.choose_sample_colors)

        # --- CZCIONKI I WYGLĄD: the common panel of all analysis windows (gui/plots/plot_style.py) ---
        from gui.plots.plot_style import PlotStylePanel
        self.style_panel = PlotStylePanel()
        # the former names of the controls, kept for code that uses them
        self.font_family_combo = self.style_panel.family
        self.font_style_combo = self.style_panel.label_style
        self.axis_font_spin = self.style_panel.label_pt
        self.tick_font_spin = self.style_panel.tick_pt
        self.title_font_spin = self.style_panel.title_pt

        self.export_excel_btn = QPushButton("Eksportuj CDL + CV do Excela (LabPlot)")
        self.export_excel_btn.setStyleSheet("background-color: #15803D; color: white; font-weight: bold; padding: 5px;")
        self.export_excel_btn.clicked.connect(self.export_cdl_and_cv_to_excel)

        self.export_img_btn = QPushButton("Zapisz wykres…")
        self.export_img_btn.setToolTip('PNG 300 DPI, PDF lub SVG, w rozmiarze z ekranu albo w cm')
        self.export_img_btn.clicked.connect(self.save_figure_for_word)

        self.calculate_btn.setStyleSheet("font-weight: bold; padding: 5px;")
        self.save_analysis_btn.setStyleSheet("background-color: #2a75ad; color: white; font-weight: bold; padding: 5px;")

        self.connect_signals()

        main_layout = QHBoxLayout(self)
        
        # --- LEWY PANEL KONTROLNY ---
        control_widget = QWidget()
        control_layout = QVBoxLayout(control_widget)
        control_layout.setContentsMargins(0, 0, 0, 0)
        
        settings_group = QGroupBox("Ustawienia wykresu i analizy")
        
        form_layout = QFormLayout()
        form_layout.setLabelAlignment(Qt.AlignLeft)
        form_layout.addRow(QLabel("Numer krzywej:"), self.curve_combobox)
        form_layout.addRow(QLabel("Potencjał [V]:"), self.potential_spinbox)
        
        settings_layout = QVBoxLayout(settings_group)
        settings_layout.addLayout(form_layout)
        settings_layout.addSpacing(6)
        settings_layout.addWidget(self.calculate_btn)
        settings_layout.addWidget(self.add_analysis_btn)
        settings_layout.addWidget(self.color_btn)
        
        settings_layout.addSpacing(10)
        settings_layout.addWidget(QLabel("<b>Zapisane wyniki:</b>"))
        settings_layout.addWidget(self.track)
        
        # Save / export buttons go to the bottom row of the window (DoubleLayerDialog)
        self.save_analysis_btn.clicked.connect(self.create_analysis)
        
        control_layout.addWidget(settings_group)
        control_layout.addWidget(self.style_panel)
        control_layout.addStretch()
        # the controls scroll when the window is low (e.g. on a MacBook Air)
        from PyQt5.QtWidgets import QScrollArea, QFrame
        control_scroll = QScrollArea()
        control_scroll.setWidgetResizable(True)
        control_scroll.setFrameShape(QFrame.NoFrame)
        control_scroll.setWidget(control_widget)
        control_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        control_scroll.setMinimumWidth(control_widget.sizeHint().width()
                                       + control_scroll.verticalScrollBar().sizeHint().width())
        self.control_scroll = control_scroll

        # --- PRAWY PANEL (WYKRES) ---
        from gui.analyses.analysis_frame import InfoBar
        self.info_bar = InfoBar('Wybierz numer krzywej i potencjał, kliknij „Oblicz CDL”, a wynik dodaj przyciskiem '
                                '„Dodaj do tabeli”. „Zapisz analizę” zapisuje wszystkie wiersze tabeli jako jedną analizę.')
        canvas_widget = QWidget()
        canvas_layout = QVBoxLayout(canvas_widget)
        canvas_layout.setContentsMargins(0, 0, 0, 0)
        canvas_layout.addWidget(self.canvas.toolbar)
        canvas_layout.addWidget(self.info_bar)
        canvas_layout.addWidget(self.canvas, 1)
        # fit results of every sample; a fixed height, so the plots do not change size after Calculate
        canvas_layout.addWidget(self._build_results_table())

        internal_splitter = QSplitter(Qt.Horizontal)
        internal_splitter.addWidget(control_scroll)
        internal_splitter.addWidget(canvas_widget)
        internal_splitter.setSizes([control_scroll.minimumWidth(), 820])
        internal_splitter.setStretchFactor(0, 0)
        internal_splitter.setStretchFactor(1, 1)
        internal_splitter.setCollapsible(0, False)
        
        main_layout.addWidget(internal_splitter)

    RESULT_COLUMNS = ['Próbka', 'Nachylenie', 'C_dl', 'r²']

    def _build_results_table(self):
        from PyQt5.QtWidgets import QTableWidget, QHeaderView, QAbstractItemView
        table = QTableWidget(0, len(self.RESULT_COLUMNS))
        table.setHorizontalHeaderLabels(self.RESULT_COLUMNS)
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for column in range(1, len(self.RESULT_COLUMNS)):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        row = table.verticalHeader().defaultSectionSize()
        table.setFixedHeight(header.sizeHint().height() + 3 * row + 2 * table.frameWidth())
        table.setToolTip('Wynik dopasowania dla każdej próbki (i cyklu). Liczby są tylko do podglądu; '
                         'zapis i eksport się nie zmieniły.')
        self.results_table = table
        return table

    def update_results_table(self):
        from PyQt5.QtWidgets import QTableWidgetItem
        from gui.plots.plot_units import with_prefix
        results = getattr(self.canvas, 'fit_results', [])
        self.results_table.setRowCount(len(results))
        for row, r in enumerate(results):
            name = QTableWidgetItem(f"\u25CF  {r['label']}")
            if r.get('color'):
                name.setForeground(QColor(r['color']))
            name.setToolTip(r['label'])
            cells = [name, QTableWidgetItem(with_prefix(r['slope'], 'A·s/V')),
                     QTableWidgetItem(with_prefix(r['cdl'], 'F')), QTableWidgetItem(f"{r['r2']:.4f}")]
            for column, item in enumerate(cells):
                self.results_table.setItem(row, column, item)

    def connect_signals(self):
        self.curve_combobox.currentIndexChanged.connect(self.replot_selected_curve)
        self.curve_combobox.currentIndexChanged.connect(self.enable_next_analysis)

        self.calculate_btn.clicked.connect(self.run_cdl_calculation)
        self.potential_spinbox.valueChanged.connect(self.canvas.move_vline)
        self.potential_spinbox.valueChanged.connect(self.enable_next_analysis)
        self.add_analysis_btn.clicked.connect(self.add_data)

        # Sygnały natychmiastowej aktualizacji czcionki na wykresach CV i CDL
        self.style_panel.changed.connect(self.apply_font_settings)

    def apply_font_settings(self, *args):
        """Stosuje wspólne ustawienia „Czcionki i wygląd” (pt, krój, styl, siatka) do wykresów CV i CDL."""
        if not hasattr(self, 'canvas') or not hasattr(self.canvas, 'figure'):
            return
        from gui.plots.plot_style import apply_style
        style = self.style_panel.style()
        if hasattr(self.canvas, 'update_units'):
            self.canvas.update_units()
        apply_style(self.canvas.figure, style)
        if hasattr(self.canvas, 'set_results_font'):
            self.canvas.set_results_font({'fontfamily': style.family, 'fontsize': style.legend_pt})

        # the margins are automatic (constrained layout); tight_layout only for a figure without it
        if self.canvas.figure.get_layout_engine() is None:
            try:
                self.canvas.figure.tight_layout()
            except Exception:
                pass
        self.canvas.draw_idle()

    @contextmanager
    def signals_blocked(self, widget):
        widget.blockSignals(True)
        try:
            yield
        finally:
            widget.blockSignals(False)

    def enable_next_analysis(self):
        self.calculate_btn.setEnabled(True)

    def set_experiments(self, experiments):
        self.experiments = experiments
        self.experiment_dict = self.manager.construct_tree_with_cycles(experiments)

        num_samples = len(self.experiment_dict.keys())
        try:
            self.cmap = cm.get_cmap('Set1', max(num_samples * 2, 1))
        except AttributeError:
            import matplotlib.pyplot as plt
            self.cmap = plt.colormaps['Set1'].resampled(max(num_samples * 2, 1))

        self.refresh_ui_state()

    def refresh_ui_state(self):
        available_curves = self.get_common_curve_indices()

        if not self.experiments or not available_curves:
            with self.signals_blocked(self.curve_combobox):
                self.previous_selection = self.curve_combobox.currentText()
                self.curve_combobox.clear()
                self.curve_combobox.setCurrentText('Dodaj pomiar do analizy')
                self.curve_combobox.setDisabled(True)
                self.calculate_btn.setDisabled(True)
            self.canvas.clear_all()
            self.update_results_table()
            return

        self.curve_combobox.setDisabled(False)
        self.calculate_btn.setDisabled(False)
        
        with self.signals_blocked(self.curve_combobox):
            self.curve_combobox.clear()
            self.curve_combobox.addItems(available_curves)

            if self.previous_selection in available_curves:
                self.curve_combobox.setCurrentText(self.previous_selection)
            elif available_curves:
                current_max_item = self.curve_combobox.count()
                self.curve_combobox.setCurrentIndex(current_max_item - 1)
                
        self.replot_selected_curve()
        
        first_exp = self.experiments[0] if self.experiments else None
        if first_exp and hasattr(first_exp, 'get_half_potential'):
            x = first_exp.get_half_potential()
            with self.signals_blocked(self.potential_spinbox):
                self.potential_spinbox.setValue(x)
            self.canvas.move_vline(x)
            
    def replot_selected_curve(self):
        self.canvas.clear_except_line()

        raw_text = self.curve_combobox.currentText()
        if raw_text and raw_text.isdigit() and self.experiment_dict:
            selected_curve = [int(raw_text)]

            for s_idx, (sample, cycle_dict) in enumerate(self.experiment_dict.items()):
                color = self.get_sample_color(sample, s_idx)
                for i, (cycle_num, experiments) in enumerate(cycle_dict.items()):
                    data_to_plot = {experiment: experiment.get_plot_data(selected_curve) for experiment in experiments}
                    self.canvas.plot_cv_curves(data_to_plot, color=color)

            self.apply_font_settings()

    def get_current_indexes(self):
        raw_text = self.curve_combobox.currentText()
        if raw_text and raw_text.isdigit():
            return [int(raw_text)]
        return None

    def get_common_curve_indices(self):
        if not self.experiments:
            return []
        
        lengths = [len(exp.data_list) for exp in self.experiments if hasattr(exp, 'data_list')]
        if not lengths:
            return []
            
        min_len = min(lengths)
        return [str(i) for i in range(min_len)]

    def run_cdl_calculation(self):
        """Pobiera parametry, liczy nachylenie i rysuje prawy wykres z zabezpieczeniem przed NoneType."""
        if not self.experiments or not self.experiment_dict:
            return

        self.canvas.clear_fit()
        chosen_potential = self.potential_spinbox.value()
        current_index = self.get_current_indexes()
        if current_index is None:
            return

        multi_index_tuples = []
        fitting_data = []
        data = []
        new_dict = {}

        for s_idx, (sample, cycle_dict) in enumerate(self.experiment_dict.items()):
            color = self.get_sample_color(sample, s_idx)
            new_dict[sample] = {}

            for i, (cycle_num, experiments) in enumerate(cycle_dict.items()):
                new_dict[sample][cycle_num] = {}
                
                try:
                    results_dict = calculate_ECSA_from_slope(
                        ECSA_experiments=experiments, 
                        potential=chosen_potential, 
                        index=current_index
                    )
                except Exception:
                    results_dict = None

                if results_dict and isinstance(results_dict, dict):
                    if 'df_fitting' in results_dict and 'df_data' in results_dict:
                        # name in the result box and the table: the sample, and the cycle when there are more
                        label = sample.sample_name if len(cycle_dict) == 1 else f'{sample.sample_name}, cykl {cycle_num}'
                        self.canvas.plot_cdl_fit(label, results_dict, color=color)

                        mi_tuple = (sample.user_tag, sample.sample_name, cycle_num, chosen_potential)
                        multi_index_tuples.append(mi_tuple)
                        fitting_data.append(results_dict['df_fitting'])
                        data.append(results_dict['df_data'])

        if fitting_data and data:
            names = ('Tag', 'Sample', 'Cycle', 'Potential [V]')
            self.fitting_data = pd.concat(fitting_data, axis=0)
            self.fitting_data.columns.names = ['Parameter']
            multiindex = pd.MultiIndex.from_tuples(multi_index_tuples, names=names)
            self.fitting_data.index = multiindex

            self.raw_data = pd.concat(data, axis=1, keys=multi_index_tuples, names=names)

            self.calculate_btn.setDisabled(True)
            self.add_analysis_btn.setEnabled(True)
        else:
            self.calculate_btn.setEnabled(True)
            self.add_analysis_btn.setDisabled(True)

        self.update_results_table()
        self.apply_font_settings()

    def add_data(self):
        if hasattr(self, 'fitting_data'):
            self.fitting_data_list.append(self.fitting_data)
            self.raw_data_list.append(self.raw_data)

            data_to_store = (self.raw_data, self.fitting_data)

            # name shown in the tracker only (the saved data are the stored tables)
            columns = [f'Wynik {self.track.tree.topLevelItemCount() + 1}', 
                       str(self.potential_spinbox.value()),
                       self.curve_combobox.currentText()]
            self.track.add_row(columns=columns, data=data_to_store)
            self.add_analysis_btn.setDisabled(True)
            
            self.analysis_done.emit()

    def join_data(self, data: list[pd.DataFrame], axis=0):
        if data is not None:
            joined_data = pd.concat(data, axis=axis)
            return joined_data

    def analysis_metadata(self) -> dict:
        """Settings and files of the saved analysis (kept apart from the tables, for a later summary)."""
        from core.experiments.analysis import describe_sources
        tree = self.track.tree
        rows = [{'potential_V': tree.topLevelItem(row).text(1), 'curve': tree.topLevelItem(row).text(2)}
                for row in range(tree.topLevelItemCount())]
        return {'parameters': {'method': 'Ia - Ic vs scan rate, Cdl = slope / 2', 'rows': rows},
                'sources': describe_sources(self.experiments)}

    def create_analysis(self):
        raw_data, fitting_data = self.track.get_data()

        if raw_data and fitting_data:
            name = analysis_manager.ask_for_analysis_name(self.default_analysis_prefix)
            if name:
                joined_raw_data = self.join_data(raw_data, axis=1)
                joined_fitting_data = self.join_data(fitting_data, axis=0)
                data = {'Raw Data': joined_raw_data,
                        'Fitting Data': joined_fitting_data}
                cdl_analysis = DoubleLayerAnalysis(
                    name=name, 
                    data=data,
                    metadata=self.analysis_metadata(),
                )   
                analysis_manager.add_analysis(cdl_analysis)

    def export_cdl_and_cv_to_excel(self):
        """Zapisuje wyliczone punkty CDL oraz krzywe CV jako kolumny X i Y do pliku Excel pod LabPlot."""
        if not self.experiment_dict:
            QMessageBox.information(self, "Brak danych", "Najpierw wybierz eksperymenty i oblicz CDL.")
            return

        from gui.plots.save_plot import ask_save_path
        file_path = ask_save_path(
            self, "Eksportuj wyniki CDL i krzywe CV do Excela (LabPlot)",
            "Wyniki_CDL_oraz_CV_LabPlot.xlsx", "Pliki Excel (*.xlsx)"
        )
        if not file_path:
            return

        try:
            # nothing added with "Dodaj": the list gives None, use the current calculation
            raw_list, fit_list = self.track.get_data() or ([], [])
            if fit_list and raw_list:
                df_fit = self.join_data(fit_list, axis=0)
                df_raw = self.join_data(raw_list, axis=1)
            elif hasattr(self, 'fitting_data') and hasattr(self, 'raw_data'):
                df_fit = self.fitting_data
                df_raw = self.raw_data
            else:
                self.run_cdl_calculation()
                df_fit = getattr(self, 'fitting_data', pd.DataFrame())
                df_raw = getattr(self, 'raw_data', pd.DataFrame())

            from gui.export_headers import (Labels, SEPARATOR, file_label, old_format, quantity, sample_label,
                                            write_readable, write_table)
            stary_format = old_format()

            # Zbieranie krzywych CV (X i Y) dla wybranego cyklu
            cv_columns = {}
            cv_pairs = []           # (measurement, quantity) of every column, for the readable headers
            max_len = 0
            selected_curve = self.get_current_indexes() or [0]
            temp_series = []

            for sample, cycle_dict in self.experiment_dict.items():
                s_name = getattr(sample, 'sample_name', str(sample))
                for cycle_num, experiments in cycle_dict.items():
                    for exp in experiments:
                        plot_df = exp.get_plot_data(selected_curve)
                        if isinstance(plot_df, list) and len(plot_df) > 0:
                            plot_df = plot_df[0]
                        if isinstance(plot_df, pd.DataFrame) and plot_df.shape[1] >= 2:
                            x_vals = plot_df.iloc[:, 0].values
                            y_vals = plot_df.iloc[:, 1].values
                            if stary_format:
                                label = f"{s_name}_{getattr(exp, 'file_name', 'CV')}"
                                names = (f"X_Potential_{label}", f"Y_Current_{label}")
                            else:
                                # "Probka_A – CV_ECSA_#1_#1 – Curve 0 – E vs RHE [V]" (the tag instead of the sample)
                                parts = [sample_label(s_name, getattr(sample, 'user_tag', '')),
                                         file_label(getattr(exp, 'file_path', getattr(exp, 'file_name', 'CV')))]
                                parts += [f'Curve {c}' for c in selected_curve]
                                names = tuple((SEPARATOR.join(parts), quantity(c)) for c in plot_df.columns[:2])
                            temp_series.append((names, x_vals, y_vals))
                            max_len = max(max_len, len(x_vals))

            for (x_name, y_name), x_vals, y_vals in temp_series:
                x_pad = np.full(max_len, np.nan)
                y_pad = np.full(max_len, np.nan)
                x_pad[:len(x_vals)] = x_vals
                y_pad[:len(y_vals)] = y_vals
                if stary_format:
                    cv_columns[x_name] = x_pad
                    cv_columns[y_name] = y_pad
                else:
                    cv_columns[len(cv_columns)] = x_pad
                    cv_columns[len(cv_columns)] = y_pad
                    cv_pairs += [x_name, y_name]

            df_cv_xy = pd.DataFrame(cv_columns)

            with pd.ExcelWriter(file_path, engine='xlsxwriter') as writer:
                if not stary_format:
                    # readable headers "Próbka – …" and "wielkość [jednostka]" (gui/export_headers.py)
                    etykiety = Labels.of(self.manager)
                    if not df_fit.empty:
                        write_readable(writer, df_fit, "CDL_Wyniki_Nachylenie", etykiety)
                    if not df_raw.empty:
                        write_readable(writer, df_raw.reset_index(drop=True), "CDL_Prosta_XY_LabPlot", etykiety)
                elif not df_fit.empty:
                    df_fit_clean = df_fit.reset_index()
                    if isinstance(df_fit_clean.columns, pd.MultiIndex):
                        df_fit_clean.columns = ["_".join(str(c) for c in col if str(c)) for col in df_fit_clean.columns.values]
                    df_fit_clean.to_excel(writer, sheet_name="CDL_Wyniki_Nachylenie", index=False)

                if stary_format and not df_raw.empty:
                    df_raw_clean = df_raw.copy()
                    if isinstance(df_raw_clean.columns, pd.MultiIndex):
                        df_raw_clean.columns = ["_".join(str(c) for c in col if str(c)) for col in df_raw_clean.columns.values]
                    df_raw_clean.reset_index(drop=True).to_excel(writer, sheet_name="CDL_Prosta_XY_LabPlot", index=False)

                if not df_cv_xy.empty:
                    if stary_format:
                        df_cv_xy.to_excel(writer, sheet_name="CV_Krzywe_XY_LabPlot", index=False)
                    else:
                        write_table(writer, df_cv_xy, cv_pairs, "CV_Krzywe_XY_LabPlot")

            QMessageBox.information(
                self, "Zapisano pomyślnie",
                f"Zapisano wyniki CDL oraz krzywe CV do pliku:\n{file_path}\n\n"
                "Arkusze z kolumnami X i Y możesz bezpośrednio wkleić do aplikacji LabPlot."
            )
        except Exception as e:
            QMessageBox.critical(self, "Błąd eksportu", f"Nie udało się zapisać pliku Excel:\n{e}")

    def save_figure_for_word(self):
        """The common "Zapisz wykres…" (PNG 300 DPI, PDF or SVG; the size on the screen or in cm)."""
        from gui.plots.save_plot import save_figure
        self.apply_font_settings()
        return save_figure(self, self.canvas)              # says "Zapisano wykres" in a bar on the plot

    def plot_file_name(self) -> str:
        """Proposed file name: CDL and the analysed samples."""
        from gui.plots.save_plot import suggested_name
        names = [getattr(s, 'sample_name', str(s)) for s in self.experiment_dict]
        return suggested_name('CDL', *[os.path.basename(str(n)) for n in names])