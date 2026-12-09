from core import AnalysisManager
import os
import sys
import re
import pandas as pd
from pathlib import Path
from PyQt5.QtWidgets import (
    QWidget, QPushButton, QHBoxLayout, QVBoxLayout, QTreeView, QFileDialog, QMessageBox,
    QAbstractItemView, QDialog, QLabel, QFormLayout, QDialogButtonBox, QAction, QMenu, QShortcut,
    QInputDialog, QLineEdit, QHeaderView, QActionGroup
)
from PyQt5.QtGui import QStandardItemModel, QStandardItem, QColor, QIcon, QKeySequence
from PyQt5.QtCore import Qt, QItemSelectionModel, pyqtSignal, QModelIndex

from core import ExperimentLoader, ExperimentManager, Experiment
from gui.widgets.gui_functions import open_file_in_system_editor
from gui.widgets.gui_functions import (
    load_files, get_save_filename, get_file, CustomMultiFolderDialog, show_origin_unavailable
)
from gui.widgets.gui_functions import origin_available, delete_shortcuts
from gui.dialogs.parameters_dialog import AreaDialog
from core.experiments.sample import Sample
from gui.widgets.small_widgets import TreeFilterProxyModel
from gui.widgets.pandas_viewer import DataPreviewDialog
from gui.resources import qrc_resources
from gui import theme


class ExperimentInfoDialog(QDialog):
    def __init__(self, experiment:Experiment, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Info: {experiment.file_name}")
        self.setMinimumWidth(350)
        self.experiment = experiment

        layout = QVBoxLayout(self)
        form = QFormLayout()
        
        self.experiment.load_meta_data()
        for key, val_tuple in experiment.get_essentials().items():
            val = val_tuple[0]
            form.addRow(f"<b>{key}</b>", QLabel(f"{val}"))
        
        layout.addLayout(form)

        self.btn_change_class = QPushButton("Pokaż dane")
        self.btn_change_class.clicked.connect(self.show_data)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.addButton(self.btn_change_class, QDialogButtonBox.ButtonRole.ActionRole)

        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

    def show_data(self):
        data = DataPreviewDialog(self.experiment)
        data.exec()
    


class ExperimentPanel(QWidget):

    itemsExported = pyqtSignal(list)
    plotRequested = pyqtSignal(list)
    parametersChanged = pyqtSignal()     # area, reference potential, Ru or ECSA changed
    dataLoaded = pyqtSignal()            # files were added to the list

    def __init__(self, loader: ExperimentLoader, manager: ExperimentManager, analysis_manager: AnalysisManager, parent=None, settings=None):
        super().__init__(parent)

        self.loader = loader
        self.manager = manager
        self.analysis_manager = analysis_manager
        self.settings = settings
        self.expanded_all = False
        
        # 1. Inicjalizacja Modelu i Widoku
        self.tree_view = QTreeView()
        self.model = theme.track_item_colors(QStandardItemModel())   # sample colours follow the theme
        self.model.setHorizontalHeaderLabels(['Pomiar', 'Typ / tag', 'ID'])

        self.proxy_model = TreeFilterProxyModel()
        self.proxy_model.setSourceModel(self.model)

        self.tree_view.setModel(self.proxy_model)
        header = self.tree_view.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tree_view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree_view.customContextMenuRequested.connect(self.open_menu)

        self.search_layout = QHBoxLayout()
        search_label = QLabel('Szukaj:')
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Wpisz fragment nazwy (⌘D)" if sys.platform == "darwin" else "Wpisz fragment nazwy (Ctrl+D)")
        self.search_layout.addWidget(search_label)
        self.search_layout.addWidget(self.search_input)

        btn_select_all_shortcut = QShortcut(QKeySequence("Ctrl+A"), self.tree_view)
        btn_select_all_shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        btn_select_all_shortcut.activated.connect(self.expand_selection_automatically)

        focus_on_filter_shortcut = QShortcut(QKeySequence("Ctrl+D"), self.tree_view)
        focus_on_filter_shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        focus_on_filter_shortcut.activated.connect(self.search_input.setFocus)

        treeview_layout = QHBoxLayout()
        treeview_layout.addWidget(self.tree_view)
        
        main_layout = QVBoxLayout(self)
        main_layout.addLayout(self.search_layout)
        main_layout.addLayout(treeview_layout)
        
        self.search_input.textChanged.connect(self.filter_tree)
        self.tree_view.doubleClicked.connect(self.on_double_clicked)
        
        self._init_actions()

    def _init_actions(self):
        def action(icon, text, slot, shortcut=None, icon_text=None, tip=None, parent=self):
            """A QAction with a Polish name; icon_text is the short label shown in the toolbar."""
            act = QAction(theme.icon(icon), text, parent)       # line icon in the colour of the theme
            if shortcut:
                act.setShortcut(shortcut)
            if icon_text:
                act.setIconText(icon_text)
            act.setToolTip(tip or text.replace('&', '').rstrip('…'))
            act.triggered.connect(slot)
            return act

        # --- Plik
        self.action_load_files = action(":file-load.png", "&Wczytaj pliki…", self.load_files, "Ctrl+O",
                                        "Wczytaj", "Wczytaj pliki .DTA")
        self.action_load_folder = action(":folder-load.png", "Wczytaj &folder…", self.load_folder, "Ctrl+Shift+O",
                                         "Folder", "Wczytaj wszystkie pliki .DTA z folderu")
        self.action_load_pickle = action(':leaf_arrow.png', 'Otwórz zapisany &stan…', self.restore_pickle,
                                         tip='Wczytaj stan programu zapisany wcześniej (plik .pkl)')
        self.action_save_pickle = action(":leaf_plus.png", "&Zapisz stan programu…", self.save_to_pickle,
                                         tip='Zapisz wczytane pomiary, parametry i analizy do pliku .pkl')

        # --- Edycja
        self.action_delete = action(":file-delete.png", "&Usuń z listy", self.delete_selected_items,
                                    tip='Usuń zaznaczone pomiary lub próbki z listy (pliki na dysku zostają)')
        self.action_delete.setShortcuts(delete_shortcuts())    # on macOS also ⌫ (Backspace)
        self.action_copy = action(":file-copy.png", "&Duplikuj zaznaczone", self.copy_selected_items, "Ctrl+C",
                                  tip='Utwórz kopie zaznaczonych pomiarów lub próbek na liście')
        self.action_set_tag = action(":tag.png", "Ustaw &tag…", self.set_tag, "Ctrl+T",
                                     tip='Ustaw tag, który łączy kilka próbek w grupę')
        self.action_select_samples = action(":select-samples.png", "Zaznacz wszystkie &próbki",
                                            self.select_all_samples, "Ctrl+Shift+A")
        self.action_select_experiments = action(":select-experiments.png", "Zaznacz wszystkie po&miary",
                                                self.select_all_experiments_globally, "Ctrl+Shift+E")
        self.action_expand_all = action(":expand.png", "&Rozwiń/zwiń wszystko", self.toggle_expand, "Ctrl+E")

        # --- Parametry
        # not Ctrl+W / Ctrl+Q: on macOS they are ⌘W (close window) and ⌘Q (quit)
        self.action_open_area_dialog = action(":parameters.png", "&Parametry pomiaru…", self._open_area_dialog,
                                              "Ctrl+Shift+P", "Parametry",
                                              'Powierzchnia elektrody, elektroda odniesienia i pH, Ru')
        self.action_set_ecsa = action(":set_ecsa.png", "Ustaw &ECSA…", self.set_ecsa, "Ctrl+Shift+C", "ECSA",
                                      'Ustaw elektrochemicznie aktywną powierzchnię (ECSA) zaznaczonych pomiarów')

        # --- Analizy
        self.action_double_layer = action(":double_layer_analysis.png", "&CDL i ECSA…", lambda: self.double_layer(),
                                          "Alt+1", tip='Pojemność warstwy podwójnej (Cdl) i ECSA z pomiarów CV')
        self.action_overpotentials = action(":overpotential_analysis.png", "&Nadpotencjały…", self.overpotentials,
                                            "Alt+2", tip='Nadpotencjały przy zadanych gęstościach prądu (LSV)')
        self.action_tafel = action(":tafel_analysis.png", "Analiza &Tafela…", self.tafel_analysis, "Alt+3",
                                   tip='Nachylenia Tafela (LSV)')
        self.action_chronopoints = action(":chronopoint_analysis.png", "C&hronopunkty…", self.chronopoint_analysis,
                                          "Alt+4", tip='Potencjał i prąd w wybranych momentach chronoamperometrii')
        self.action_mean = action(":group.png", "Ś&rednia krzywa…", self.open_mean_calculator,
                                  tip='Średnia z zaznaczonych krzywych, z odchyleniem standardowym')
        self.action_mini_origin = action(":mini_origin.png", "&Mini Origin…", self.open_mini_origin, "Alt+5",
                                         "Mini Origin", 'Dopracowany wykres zaznaczonych pomiarów do publikacji')
        self.action_deareis = action(":dear_eis.png", "&DearEIS (analiza EIS)…", lambda: self.open_deareis(), "Alt+6",
                                     tip='Otwórz zaznaczone pomiary EIS w programie DearEIS')

        # --- Eksport
        self.action_save_all = action(":disk.png", 'Wszystkie &próbki do Excela', self.save_all, "Ctrl+Shift+S",
                                      tip='Zapisz każdą próbkę do osobnego pliku Excel w wybranym folderze')
        self.action_save_excel_summary = action(":lab_plot.png", "&Analizy do Excela (LabPlot)…",
                                                self.save_summary_to_excel, "Alt+7",
                                                tip='Zapisz wyniki analiz i krzywe do jednego pliku Excel (np. dla LabPlot)')
        self.action_export_to_hd5 = action(":save_hd5.png", 'Do &HDF5…', self.save_both_to_hd5,
                                           tip='Zapisz dane zaznaczonych próbek i analizy do pliku HDF5')
        self.action_export_to_zview = action(":zview.png", 'Pliki EIS do &ZView (.z60)…', self.export_to_zview,
                                             tip='Zapisz zaznaczone pomiary EIS (albo pliki EIS z wybranych folderów) '
                                                 'jako pliki ZView .z60')
        self.action_export_samples_to_origin = action(":origin.ico", 'Do &Origin…', self.export_samples_to_origin,
                                                      tip='Eksportuj zaznaczone próbki do Origin')
        # Shown only where Origin export can work (Windows with originpro), hidden on macOS and Linux
        self.action_export_samples_to_origin.setVisible(origin_available())

        # headers of the Excel files: one of three (gui/export_headers.py), remembered
        from gui import export_headers
        self.headers_group = QActionGroup(self)
        self.headers_group.setExclusive(True)
        styles = [
            ('action_headers_two_rows', export_headers.TWO_ROWS, 'Nagłówki w Excelu: dwa wiersze',
             'Domyślne: nad kolumnami pomiaru „Próbka – plik”, pod nim „wielkość [jednostka]”.'),
            ('action_headers_one_row', export_headers.ONE_ROW, 'Nagłówki w Excelu: jeden wiersz (LabPlot)',
             'Jeden wiersz „Próbka – plik – wielkość [jednostka]”: od razu nazwy kolumn w LabPlot.'),
            ('action_old_headers', export_headers.OLD, 'Nagłówki w Excelu: stary format',
             'Jak dawniej: ścieżka pliku i kilka wierszy nagłówka, pusty wiersz i numery wierszy.'),
        ]
        current = export_headers.header_style()
        for name, style, text, tip in styles:
            act = QAction(text, self)
            act.setCheckable(True)
            act.setChecked(style == current)
            act.setToolTip(tip)
            act.setStatusTip(tip)
            act.toggled.connect(lambda on, style=style: on and export_headers.set_header_style(style))
            self.headers_group.addAction(act)
            setattr(self, name, act)

    def menu_layout(self) -> list[tuple[str, list]]:
        """Menus of the main window, in order; None in a list is a separator. Every action is in one menu."""
        return [
            ('&Plik', [self.action_load_files, self.action_load_folder, None,
                       self.action_load_pickle, self.action_save_pickle]),
            ('&Edycja', [self.action_delete, self.action_copy, self.action_set_tag, None,
                         self.action_select_samples, self.action_select_experiments, self.action_expand_all]),
            ('P&arametry', [self.action_open_area_dialog, self.action_set_ecsa]),
            ('A&nalizy', [self.action_double_layer, self.action_overpotentials, self.action_tafel,
                          self.action_chronopoints, self.action_mean, None,
                          self.action_mini_origin, self.action_deareis]),
            ('E&ksport', [self.action_save_all, self.action_save_excel_summary, self.action_export_to_hd5,
                          self.action_export_to_zview, self.action_export_samples_to_origin, None,
                          self.action_headers_two_rows, self.action_headers_one_row, self.action_old_headers]),
        ]

    def toolbar_layout(self) -> list:
        """
        The single toolbar: actions, None for a separator, or the name of a menu from menu_layout,
        which becomes a button that opens that menu.
        Mini Origin has no button of its own: it is in Analizy (Alt+5) and in the context menus.
        """
        return [self.action_load_files, self.action_load_folder, None,
                self.action_open_area_dialog, self.action_set_ecsa, None,
                'A&nalizy', None,
                'E&ksport']

    def open_mean_calculator(self, experiments=None):
        """Mean curve of the given experiments (default: the selected ones)."""
        from gui.analyses.mean_calculator import MeanCalculator
        if not experiments:
            experiments = self.get_selected_experiments()
        if not experiments:
            QMessageBox.information(self, 'Brak zaznaczenia', 'Zaznacz pomiary, z których ma powstać średnia krzywa.')
            return None
        return MeanCalculator(self, experiments)

    # =========================================================================
    # URUCHAMIANIE DEAREIS ORAZ ZBIORCZY ZAPIS PODSUMOWANIA DO EXCELA (.XLSX)
    # =========================================================================
    def open_deareis(self, experiments=None):
        """
        Start DearEIS with the files of the given EIS experiments (default: the selected ones);
        without EIS experiments DearEIS opens empty. See gui/integrations/deareis.py.
        """
        from core.experiments import EIS
        from gui.integrations import deareis
        if experiments is None:
            experiments = self.get_selected_experiments()
        files = [e.file_path for e in experiments if isinstance(e, EIS)]
        return deareis.open_deareis(self, files)

    def save_summary_to_excel(self):
        """
        Zapisuje jeden zbiorczy plik Excel (.xlsx), w którym na osobnych arkuszach
        znajdują się wyniki CDL, obrobione krzywe LSV, CV oraz inne analizy (do wklejenia w LabPlot).
        """
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Zapisz zbiorcze podsumowanie analiz do Excela",
            "Podsumowanie_Analiz_CDL_LSV.xlsx", "Pliki Excel (*.xlsx)"
        )
        if not file_path:
            return

        try:
            # Pobieramy zaznaczone próbki lub wszystkie próbki z drzewa, jeśli nic nie zaznaczono
            node_type, selected_objs, _ = self._get_business_objects_from_selection()
            if node_type == "SAMPLE" and selected_objs:
                sample_objects = selected_objs
            else:
                sample_objects = []
                for r in range(self.model.rowCount()):
                    item = self.model.item(r)
                    if item and isinstance(item.data(Qt.UserRole), Sample):
                        sample_objects.append(item.data(Qt.UserRole))

            zapisane_arkusze = []
            uzyte_nazwy = set()

            def bezpieczna_nazwa_arkusza(proponowana):
                czysta = re.sub(r'[\[\]\:\*\?\/\\]', '_', str(proponowana)).strip("_")
                if not czysta:
                    czysta = "Arkusz"
                baza = czysta[:28]
                nazwa = baza
                licznik = 1
                while nazwa.upper() in uzyte_nazwy:
                    nazwa = f"{baza[:25]}_{licznik}"
                    licznik += 1
                uzyte_nazwy.add(nazwa.upper())
                return nazwa

            from gui.export_headers import Labels, old_format, write_readable
            etykiety = Labels.of(self.manager)

            def zapisz_df_na_arkusz(writer, df, nazwa_arkusza):
                if df is None or not isinstance(df, pd.DataFrame) or df.empty:
                    return
                ark = bezpieczna_nazwa_arkusza(nazwa_arkusza)
                if old_format():
                    # the old headers: path, cycle and column name joined with "_"
                    df_out = df.copy()
                    if isinstance(df_out.index, pd.MultiIndex) or df_out.index.name is not None:
                        df_out = df_out.reset_index()
                    if isinstance(df_out.columns, pd.MultiIndex):
                        df_out.columns = ["_".join(str(c) for c in col if str(c) != "") for col in df_out.columns.values]
                    df_out.to_excel(writer, sheet_name=ark, index=False)
                else:
                    # "Próbka – plik" over the columns and "wielkość [jednostka]" under it, or one row
                    write_readable(writer, df, ark, etykiety)
                zapisane_arkusze.append(ark)

            with pd.ExcelWriter(file_path, engine="xlsxwriter") as writer:
                # 1. Zapis wszystkich wykonanych analiz z AnalysisManager (np. CDL, Tafel, Overpotentials)
                try:
                    analysis_dict = self.analysis_manager.get_analysis_to_hd5()
                    if isinstance(analysis_dict, dict):
                        for key, df_val in analysis_dict.items():
                            czysta_etykieta = key.replace("/analyses/", "").replace("/", "_")
                            zapisz_df_na_arkusz(writer, df_val, czysta_etykieta)
                except Exception:
                    pass

                # 2. Zapis obrobionych wyników z próbek (osobne arkusze dla LSV, ECSA/CV itd.)
                for sample_obj in sample_objects:
                    s_name = os.path.basename(str(sample_obj.sample_name))
                    try:
                        multiindex = self.manager.create_multiindexes(sample_obj)
                        for multi_name, multi_i in multiindex.items():
                            joined_multi = self.manager.join_data(multi_i, axis=1)
                            typ_exp = "_".join(str(m) for m in multi_name if m)
                            zapisz_df_na_arkusz(writer, joined_multi, f"{typ_exp}_{s_name}")
                    except Exception:
                        continue

            if zapisane_arkusze:
                lista_txt = "\n• ".join(zapisane_arkusze[:12])
                QMessageBox.information(
                    self, "Zapisano podsumowanie analiz",
                    f"Zapisano plik Excel:\n{file_path}\n\n"
                    f"Utworzone zakładki ({len(zapisane_arkusze)}):\n• {lista_txt}\n\n"
                    "Kolumny X i Y z każdego arkusza możesz wklejać bezpośrednio do programu LabPlot."
                )
            else:
                QMessageBox.information(
                    self, "Brak przeliczonych danych",
                    "Nie znaleziono zapisanych analiz ani przeliczonych próbek (najpierw wybierz „Przelicz” w menu pomiarów lub zapisz analizę CDL)."
                )
        except Exception as e:
            QMessageBox.critical(self, "Błąd zapisu Excel", f"Nie udało się zapisać podsumowania:\n{e}")

    # =========================================================================
    # TRANSLATOR INDEKSÓW (SERCE ARCHITEKTURY)
    # =========================================================================
    def export_samples_to_origin(self):
        try:
            from gui.integrations.origin_export import create_sheet, create_or_get_book
        except ImportError:
            show_origin_unavailable(self)
            return
        _, sample_objects, _ = self._get_business_objects_from_selection()
        sample_objects:list[Sample]

        if len(sample_objects) == 0:
            QMessageBox.information(None, 'Zaznacz próbki', 'Zaznacz co najmniej jedną próbkę (folder) i spróbuj ponownie.')
            return

        for sample_object in sample_objects:
            multiindex = self.manager.create_multiindexes(sample_object)
            workbook = create_or_get_book(sample_object.sample_name)
            for multi_name, multi_i in multiindex.items():
                joined_multi = self.manager.join_data(multi_i, axis = 1)
                create_sheet(joined_multi, sheet_name = '_'.join(multi_name), workbook = workbook, comment = sample_object.user_tag)

    def get_exp_data_to_hd5(self):
        from pandas import HDFStore
        _, sample_objects, _ = self._get_business_objects_from_selection()
        sample_objects:list[Sample]

        if len(sample_objects) == 0:
            QMessageBox.information(None, 'Zaznacz próbki', 'Zaznacz co najmniej jedną próbkę (folder) i spróbuj ponownie.')
            return

        hd5_dict = {}
        for sample_object in sample_objects:
            sample_name = sample_object.sample_name
            multiindex = self.manager.create_multiindexes(sample_object)
            for multi_name, multi_i in multiindex.items():
                joined_multi = self.manager.join_data(multi_i, axis = 1)
                experiment_type = '_'.join(multi_name)
                key = f"/samples/{sample_name}/{experiment_type}"
                hd5_dict[key] = joined_multi
        return hd5_dict

    def save_both_to_hd5(self):
        from pandas import HDFStore

        # Collect the data first: if no samples are selected, a message was already shown
        exp_dict = self.get_exp_data_to_hd5()
        if exp_dict is None:
            return

        file_path, _ = QFileDialog.getSaveFileName(self, 'Zapisz do HDF5', '', 'Pliki HDF5 (*.h5);;Wszystkie pliki (*)')
        if not file_path:
            return

        file_path = Path(file_path)
        if file_path.suffix.lower() not in ('.h5', '.hdf5'):
            file_path = file_path.with_suffix(file_path.suffix + '.h5')

        exp_dict.update(self.analysis_manager.get_analysis_to_hd5())

        with HDFStore(str(file_path), mode = 'w') as store:
            for key, data in exp_dict.items():
                store[key] = data

        QMessageBox.information(self, 'Zapisano', f'Zapisano {len(exp_dict)} tabel do pliku:\n{file_path}')

    def save_all(self):
        """Every sample to its own Excel file, in a folder chosen now (asks before overwriting)."""
        from gui.excel_export import save_samples
        sample_items = self.select_all_samples()
        _, sample_objects, _ = self._get_business_objects_from_selection(sample_items)
        return save_samples(self, sample_objects)

    def set_tag(self):
        _, items, indexes = self._get_business_objects_from_selection()
        user_tag_string, ok = QInputDialog.getText(self, 'Ustaw tag', 'Tag, który łączy kilka próbek w grupę:')
        if user_tag_string and ok:
            try:
                self.manager.apply_parameter(items, 'user_tag', user_tag_string)
                for index in indexes:
                    class_idx = index.siblingAtColumn(1)
                    self.model.setData(class_idx, user_tag_string)
            except:
                return

    def set_ecsa(self):
        _, items, indexes = self._get_business_objects_from_selection()
        ecsa_string, ok = QInputDialog.getText(self, 'Ustaw ECSA', 'Elektrochemicznie aktywna powierzchnia (ECSA) w cm²:')

        if ecsa_string and ok:
            try:
                ecsa_float = float(ecsa_string)
                self.manager.apply_parameter(items, 'ecsa', ecsa_float)
                self.parametersChanged.emit()
            except:
                QMessageBox.information(self, 'Nie ustawiono ECSA', 'Wpisz liczbę, np. 1.25 (kropka jako separator dziesiętny).', QMessageBox.Ok)
                return

    def _get_business_objects_from_selection(self, clicked_proxy_index=None) -> tuple[str, list]:
        selection_model = self.tree_view.selectionModel()
        
        if clicked_proxy_index is not None and not isinstance(clicked_proxy_index, bool):
            if not selection_model.isSelected(clicked_proxy_index):
                proxy_indices = [clicked_proxy_index.siblingAtColumn(0)]
            else:
                proxy_indices = selection_model.selectedRows(0)
        else:
            proxy_indices = selection_model.selectedRows(0)

        if not proxy_indices:
            return "NONE", [], "NONE"

        found_samples = []
        found_experiments = []
        source_indexes = []

        for idx in proxy_indices:
            source_index = self.proxy_model.mapToSource(idx)
            source_indexes.append(source_index)

            obj = source_index.data(Qt.UserRole)
            
            if isinstance(obj, Sample):
                if obj not in found_samples:
                    found_samples.append(obj)
            elif isinstance(obj, Experiment):
                if obj not in found_experiments:
                    found_experiments.append(obj)

        if found_samples and not found_experiments:
            return "SAMPLE", found_samples, source_indexes

        if found_experiments and not found_samples:
            return "EXPERIMENT", found_experiments, source_indexes

        if found_samples and found_experiments:
            msg_box = QMessageBox(self)
            msg_box.setWindowTitle("Niejasne zaznaczenie")
            msg_box.setText("Zaznaczono jednocześnie Próbki (Foldery) oraz Eksperymenty (Pliki).\n"
                            "Które obiekty chcesz wziąć pod uwagę?")
            
            btn_samples = msg_box.addButton("Tylko Próbki", QMessageBox.ButtonRole.YesRole)
            btn_experiments = msg_box.addButton("Tylko Eksperymenty", QMessageBox.ButtonRole.NoRole)
            btn_cancel = msg_box.addButton("Anuluj", QMessageBox.ButtonRole.RejectRole)
            
            msg_box.exec_()
            clicked_btn = msg_box.clickedButton()
            
            if clicked_btn == btn_samples:
                return "SAMPLE", found_samples, source_indexes
            elif clicked_btn == btn_experiments:
                return "EXPERIMENT", found_experiments, source_indexes
            else:
                return "NONE", [], "NONE"

        return "NONE", [], "NONE"

    # =========================================================================
    # MENU KONTEKSTOWE
    # =========================================================================

    def open_menu(self, position):
        proxy_index = self.tree_view.indexAt(position)
        if not proxy_index.isValid():
            return

        node_type, business_objects, _ = self._get_business_objects_from_selection(proxy_index)
        if node_type == "NONE" or not business_objects:
            return

        menu = QMenu(self)
        if node_type == "SAMPLE":
            self._build_sample_menu(menu, business_objects)
        elif node_type == "EXPERIMENT":
            self._build_experiment_menu(menu, business_objects)

        if not menu.isEmpty():
            menu.exec(self.tree_view.viewport().mapToGlobal(position))

    def _build_sample_menu(self, menu: QMenu, samples: list[Sample]):
        all_experiments = []
        for s in samples:
            all_experiments.extend(s.experiments)

        batch_act = menu.addAction(f"Przelicz i zapisz wszystkie pomiary (próbki: {len(samples)})")
        
        def process_sample_and_ui():
            self._bulk_process(all_experiments)
            items_to_color = []
            for sample in samples:
                for row in range(self.model.rowCount()):
                    item = self.model.item(row)
                    if item and item.data(Qt.UserRole) == sample:
                        items_to_color.append(item)
            self.color_items(items_to_color, theme.color('batch_bg'))

        batch_act.triggered.connect(process_sample_and_ui)
        
        menu.addSeparator()
        origin_sample_act = menu.addAction("Mini Origin…")
        origin_sample_act.triggered.connect(self.open_mini_origin)

        excel_summary_act = menu.addAction("Analizy do Excela (LabPlot)…")
        excel_summary_act.triggered.connect(self.save_summary_to_excel)

        menu.addSeparator()
        delete_folder_act = menu.addAction("Usuń zaznaczone próbki z listy")
        delete_folder_act.triggered.connect(lambda: self._delete_samples_logic(samples))

        batch_apply_parameters = menu.addAction("Parametry dla wszystkich pomiarów próbki…")
        batch_apply_parameters.triggered.connect(lambda: self._open_area_dialog(all_experiments))

    def _build_experiment_menu(self, menu: QMenu, experiments: list[Experiment]):
        amount = len(experiments)

        info_act = menu.addAction("Szczegóły pomiaru…")
        info_act.setEnabled(amount == 1)
        if amount == 1:
            info_act.triggered.connect(lambda: self._show_experiment_info(experiments[0]))

        note_act = menu.addAction("Otwórz w edytorze tekstu")
        note_act.triggered.connect(lambda: [open_file_in_system_editor(e.file_path) for e in experiments])

        menu.addSeparator()
        proc_act = menu.addAction("Przelicz")
        proc_act.triggered.connect(lambda: self._bulk_process(experiments))

        param_act = menu.addAction("Parametry pomiaru…")
        param_act.triggered.connect(lambda: self._open_area_dialog(experiments))

        ecsa_act = menu.addAction("Ustaw ECSA…")
        ecsa_act.triggered.connect(self.set_ecsa)
        
        save_act = menu.addAction('Zapisz do Excela…')
        save_act.triggered.connect(lambda: self.quick_save_logic(experiments))

        plot_act = menu.addAction('Pokaż na wykresie')
        plot_act.triggered.connect(lambda: self.plotRequested.emit(experiments))
        
        origin_act = menu.addAction("Mini Origin…")
        origin_act.triggered.connect(self.open_mini_origin)

        mean_act = menu.addAction('Średnia krzywa…')
        mean_act.triggered.connect(lambda: self.open_mean_calculator(experiments))

        ecsa_exps = [e for e in experiments if getattr(e, 'object_type', None) == 'ECSA' or e.__class__.__name__ == 'ECSA']
        if ecsa_exps:
            menu.addSeparator()
            ecsa_menu = menu.addMenu("ECSA")
            ecsa_calc_act = ecsa_menu.addAction(f"Oblicz Cdl i ECSA w oknie CDL ({len(ecsa_exps)})")
            ecsa_calc_act.triggered.connect(lambda: self.double_layer(ecsa_exps))

        eis_exps = [e for e in experiments if getattr(e, 'object_type', None) == 'EIS' or e.__class__.__name__ == 'EIS']
        if eis_exps:
            from core.experiments import EIS
            from gui.widgets.small_widgets import DataSelector
            eis_exps: list[EIS]
            menu.addSeparator()
            eis_menu = menu.addMenu("EIS")
            eis_ru_act = eis_menu.addAction("Ru automatycznie (z widma)")
            eis_ru_act.triggered.connect(lambda: self.get_and_set_Ru(eis_exps[0]))

            eis_ru_interactive_act = eis_menu.addAction("Wybierz Ru na wykresie…")
            eis_ru_interactive_act.triggered.connect(lambda x: DataSelector(self.manager, experiments, object_type = EIS, callback = apply))

            eis_deareis_act = eis_menu.addAction("Otwórz w programie DearEIS")
            eis_deareis_act.triggered.connect(lambda: self.open_deareis(eis_exps))

            def apply(Ru_value):
                sample = self.manager.find_sample(experiments[0])
                for experiment in sample:
                    experiment.set_Ru(Ru_value[0])
                self.parametersChanged.emit()
                QMessageBox.information(self, 'Ustawiono Ru', f'Ru = {Ru_value[0]} dla próbki:\n{sample.sample_name}', QMessageBox.Ok)

    def get_and_set_Ru(self, selected_experiment = None):
        if selected_experiment:
            Ru_to_set = selected_experiment.get_Ru()
            sample = self.manager.find_sample(selected_experiment)
            for exp in sample:
                exp.set_Ru(Ru_to_set)
            self.parametersChanged.emit()
            QMessageBox.information(self, 'Ustawiono Ru', f'Ru = {Ru_to_set} dla próbki:\n{sample.sample_name}', QMessageBox.Ok)

    def copy_selected_items(self):
        node_type, objects, _ = self._get_business_objects_from_selection()
        if not objects:
            return

        if node_type == "SAMPLE":
            reply = QMessageBox.question(self, 'Duplikowanie próbek', 'Utworzyć kopie zaznaczonych próbek na liście?', QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                for sample in objects:
                    for experiment in sample.experiments:
                        new_sample, _ = self.manager.copy_experiment(experiment, new_id=self.loader.get_counter(), sample_name=sample.sample_name + "Copy")
                        self.loader.update_counter(1)
                    self.refresh_sample_in_model(new_sample)
        
        elif node_type == "EXPERIMENT":
            for experiment in objects:
                new_experiment = self.manager.copy_experiment(experiment, new_id=self.loader.get_counter())
                self.loader.update_counter(1)
                
                for row in range(self.model.rowCount()):
                    parent_item = self.model.item(row)
                    sample_obj = parent_item.data(Qt.UserRole)
                    if sample_obj and experiment in sample_obj.experiments:
                        self.add_experiment_to_item(parent_item, new_experiment)
                        break

    def delete_selected_items(self, checked_index=None):
        node_type, objects, _ = self._get_business_objects_from_selection(checked_index)
        if not objects:
            if checked_index is None:
                QMessageBox.information(self, 'Brak zaznaczenia', 'Zaznacz pomiary lub próbki do usunięcia z listy.')
            return

        if node_type == "SAMPLE":
            self._delete_samples_logic(objects)
        elif node_type == "EXPERIMENT":
            # Ask first, like for samples: on macOS the ⌫ key now deletes, so a slip is easier
            names = '\n'.join(f'• {exp.file_name}' for exp in objects[:10])
            if len(objects) > 10:
                names += f'\n... i {len(objects) - 10} więcej'
            reply = QMessageBox.question(self, 'Usuwanie pomiarów',
                                         f'Usunąć z listy {len(objects)} zaznaczonych pomiarów?\n\n{names}\n\n'
                                         'Pliki na dysku nie zostaną usunięte.',
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply != QMessageBox.Yes:
                return
            for exp in objects:
                self.manager.delete_experiment_by_id(exp.id)
                self._remove_experiment_from_model(exp)

    def _remove_experiment_from_model(self, exp: Experiment):
        """Remove the tree row of one experiment (and its sample row, if it became empty)."""
        for r in range(self.model.rowCount()):
            parent_item = self.model.item(r)
            if not parent_item:
                continue
            for child_row in range(parent_item.rowCount()):
                child_item = parent_item.child(child_row, 0)
                if child_item and child_item.data(Qt.UserRole) == exp:
                    parent_item.removeRow(child_row)
                    if parent_item.rowCount() == 0:
                        self.model.removeRow(r)
                    return

    def _delete_samples_logic(self, samples: list[Sample]):
        reply = QMessageBox.question(self, 'Usuwanie próbek', f'Usunąć z listy {len(samples)} zaznaczonych próbek?\n\nPliki na dysku nie zostaną usunięte.', QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            for sample in samples:
                self.manager.delete_sample(sample)
                for row in range(self.model.rowCount()):
                    item = self.model.item(row)
                    if item and item.data(Qt.UserRole) == sample:
                        self.model.removeRow(row)
                        break

    def quick_save_logic(self, experiments: list[Experiment]):
        """The given measurements to one Excel file chosen now (sheets by tag)."""
        from gui.excel_export import save_experiments
        return save_experiments(self, experiments)

    def double_layer(self, experiments=None):
        """Open the CDL window with the given experiments (default: the selected ones); only ECSA CVs are used."""
        from gui.analyses.double_layer import DoubleLayerDialog
        if experiments is None:
            _, selected_experiments, _ = self._get_business_objects_from_selection()
        else:
            selected_experiments = experiments
        filtered = self.manager.filter(selected_experiments, object_type='ECSA')
        sample_experiment_tree = self.manager.construct_tree(filtered)

        x = DoubleLayerDialog(sample_experiment_tree, manager = self.manager)
        x.exec()

    def overpotentials(self):
        from gui.analyses.overpotentials import OverpotentialsWindow
        _, selected_experiments, _ = self._get_business_objects_from_selection()
        filtered = self.manager.filter(selected_experiments, object_type = 'LinearVoltammetry')
        sample_experiment_tree = self.manager.construct_tree(filtered)
        x = OverpotentialsWindow(sample_experiment_tree, manager = self.manager)
        x.exec()

    def tafel_analysis(self):
        from gui.analyses.tafel import TafelAnalysisWindow
        _, selected_experiments, _ = self._get_business_objects_from_selection()
        filtered = self.manager.filter(selected_experiments, object_type = 'LinearVoltammetry')
        sample_experiment_tree = self.manager.construct_tree(filtered)
        x = TafelAnalysisWindow(sample_experiment_tree, manager = self.manager)
        x.exec()

    def chronopoint_analysis(self):
        from gui.analyses.chronopoints import ChronopointsAnalysisWindow
        _, selected_experiments, _ = self._get_business_objects_from_selection()
        filtered = self.manager.filter(selected_experiments, object_type = 'Chronoamperometry')
        sample_experiment_tree = self.manager.construct_tree(filtered)
        x = ChronopointsAnalysisWindow(sample_experiment_tree, manager = self.manager)
        x.exec()

    def open_mini_origin(self):
        from gui.analyses.mini_origin import MiniOriginDialog
        _, selected_objects, _ = self._get_business_objects_from_selection()
        
        if not selected_objects:
            QMessageBox.information(self, "Brak zaznaczenia", "Zaznacz co najmniej jeden eksperyment lub próbkę.")
            return

        dialog = MiniOriginDialog(selected_objects, manager=self.manager, parent=self)
        dialog.exec()

    def on_double_clicked(self, proxy_index):
        if proxy_index.column() != 0:
            proxy_index = proxy_index.siblingAtColumn(0)

        source_index = self.proxy_model.mapToSource(proxy_index)
        identity = source_index.data(Qt.UserRole)

        # A double click on a sample only expands or collapses it (the tree view does that itself)
        if isinstance(identity, Experiment):
            self._show_experiment_info(identity)

    def _show_experiment_info(self, experiment: Experiment):
        dialog = ExperimentInfoDialog(experiment, self)
        dialog.exec()

    def export_to_zview(self):
        from gui.integrations.zview import export_to_zview
        return export_to_zview(self)

    def _bulk_process(self, experiments: list[Experiment]):
        for exp in experiments:
            exp.process_data()
        self.update_status_colours()
        self.tree_view.update()

    def update_status_colours(self):
        """Colours of the samples (all / some / no measurements processed) and of the processed
        measurements, in place: the tree keeps what is expanded and selected."""
        for row in range(self.model.rowCount()):
            parent_item = self.model.item(row)
            sample = parent_item.data(Qt.UserRole) if parent_item else None
            if sample is None or not hasattr(sample, 'experiments'):
                continue
            process_status = [exp.isProcessed for exp in sample]
            color = 'status_ok' if all(process_status) else 'status_partial' if any(process_status) else 'status_bad'
            parent_item.setForeground(theme.color(color))
            for child_row in range(parent_item.rowCount()):
                child = parent_item.child(child_row, 0)
                if child is not None and hasattr(child.data(Qt.UserRole), 'processed_data'):
                    child.setForeground(theme.color('status_ok'))

    def _open_area_dialog(self, experiments: list[Experiment]):
        if isinstance(experiments, bool):
            _, experiments_to_process, _ = self._get_business_objects_from_selection()
        else:
            experiments_to_process = experiments

        dialog = AreaDialog(experiments = experiments_to_process, manager = self.manager)
        dialog.load_from_settings()

        if dialog.exec() == QDialog.Accepted:
            data = dialog.get_data()
            for exp in experiments_to_process:
                exp.set_processing_parameters(geometrical_area=data['geometrical_area'],
                                              reference_potential=data['reference_potential'],
                                              Ru=data['Ru'])
                
                for row in range(self.model.rowCount()):
                    parent = self.model.item(row)
                    for child_row in range(parent.rowCount()):
                        item = parent.child(child_row, 0)
                        if item and item.data(Qt.UserRole) == exp:
                            item.setToolTip(f"Powierzchnia: {data['geometrical_area']} cm²")
            dialog.save_to_settings()
            self.parametersChanged.emit()

    def color_items(self, items: list[QStandardItem], color=None):
        if isinstance(color, QColor):
            for item in items:
                item.setBackground(color)

    # =========================================================================
    # ZAAWANSOWANE OPERACJE NA ZAZNACZENIACH (ZAPOBIEGANIE BŁĘDOM PROXY)
    # =========================================================================

    def select_all_samples(self):
        selection_model = self.tree_view.selectionModel()
        root_count = self.proxy_model.rowCount(QModelIndex())
        for row in range(root_count):
            sample_index = self.proxy_model.index(row, 0, QModelIndex())
            selection_model.select(sample_index, QItemSelectionModel.Select | QItemSelectionModel.Rows)

    def select_experiment_siblings(self, experiment_proxy_index: QModelIndex):
        siblings = self.get_siblings(experiment_proxy_index)
        selection_model = self.tree_view.selectionModel()

        for sibling in siblings:
            selection_model.select(sibling, QItemSelectionModel.Select | QItemSelectionModel.Rows)

    def get_siblings(self, experiment_proxy_index):
        parent = experiment_proxy_index.parent()
        siblings = []
        if not parent.isValid():
            return 
        siblings_count = self.proxy_model.rowCount(parent)
        for row in range(siblings_count):
            sibling_index = self.proxy_model.index(row, 0, parent)
            siblings.append(sibling_index)
        return siblings

    def select_all_experiments_globally(self):
        selection_model = self.tree_view.selectionModel()
        root_count = self.proxy_model.rowCount(QModelIndex())
        for s_row in range(root_count):
            sample_index = self.proxy_model.index(s_row, 0, QModelIndex())
            exp_count = self.proxy_model.rowCount(sample_index)
            for e_row in range(exp_count):
                global_exp_index = self.proxy_model.index(e_row, 0, sample_index)
                selection_model.select(global_exp_index, QItemSelectionModel.Select | QItemSelectionModel.Rows)
        self.tree_view.expandAll()

    def expand_selection_automatically(self):
        selected = self.tree_view.selectionModel().selectedRows(0)
        if not selected:
            return

        first_index = selected[0]
        if not first_index.parent().isValid():
            self.select_all_samples()
        else:
            parent_proxy_index = first_index.parent()
            local_children_count = self.proxy_model.rowCount(parent_proxy_index)
            if len(selected) >= local_children_count:
                self.select_all_experiments_globally()
            else:
                self.select_experiment_siblings(first_index)

    # =========================================================================
    # POZOSTAŁE METODY POMOCNICZE (WSPARCIE DANYCH)
    # =========================================================================

    def load_folder(self): 
        files, ok = CustomMultiFolderDialog.get_folders(self)
        if not ok:
            return
        if not files:
            QMessageBox.information(self, 'Nie znaleziono plików',
                                    'W wybranych folderach nie ma plików .DTA ani .GSequence.')
            return
        sequence_files = self.load_data(files)
        for gsequence in sequence_files:
            self.manager.set_sequence(sequence_path = gsequence,
                                      sample_name = str(gsequence.parent))

    def load_files(self):
        files = load_files(self)
        if files: 
            sequence_files = self.load_data(files)
            if sequence_files:
                for gsequence in sequence_files:
                    self.manager.set_sequence(sequence_path = gsequence,
                                              sample_name = str(gsequence.parent))

    def load_data(self, files:list[Path], show_report: bool = True):
        sequence_files = []
        skipped = []          # (file name, reason) of files that could not be loaded
        touched_samples = []  # samples to redraw once, instead of after every single file
        vs_eoc_files = []     # (file name, setpoint names) with setpoints defined vs Eoc

        for file in files:
            if 'GSequence' in file.suffix:
                sequence_files.append(file)
                continue
            try:
                experiment = self.loader.create_experiment(str(file))
            except Exception as e:
                skipped.append((file.name, f'{type(e).__name__}: {e}'))
                continue
            if experiment is None:
                skipped.append((file.name, 'pusty plik'))
                continue

            sample = self.manager.add_experiment(experiment, sample_name=str(file.parent))
            if not any(sample is s for s in touched_samples):
                touched_samples.append(sample)

            vs_eoc = getattr(experiment, 'setpoints_vs_eoc', [])
            if vs_eoc:
                vs_eoc_files.append((file.name, vs_eoc))

        for sample in touched_samples:
            self.refresh_sample_in_model(sample)
        if touched_samples:
            self.dataLoaded.emit()

        if skipped and show_report:
            max_listed = 20
            lines = [f'• {name} ({reason})' for name, reason in skipped[:max_listed]]
            if len(skipped) > max_listed:
                lines.append(f'… i {len(skipped) - max_listed} więcej')
            QMessageBox.warning(self, 'Nie wczytano części plików',
                                f'Nie udało się wczytać plików: {len(skipped)}\n\n' + '\n'.join(lines))

        if vs_eoc_files and show_report:
            max_listed = 20
            lines = [f'• {name}: {", ".join(setpoints)}' for name, setpoints in vs_eoc_files[:max_listed]]
            if len(vs_eoc_files) > max_listed:
                lines.append(f'… i {len(vs_eoc_files) - max_listed} więcej')
            QMessageBox.warning(
                self, 'Nastawy potencjału względem Eoc',
                f'Pliki z nastawami potencjału względem potencjału obwodu otwartego '
                f'(flaga T w nagłówku): {len(vs_eoc_files)}\n\n' + '\n'.join(lines) + '\n\n'
                'Zmierzony potencjał (Vf) jest względem elektrody odniesienia i nie jest zmieniany. '
                'Wartości wzięte z tych nastaw w nagłówku są jednak względem Eoc, a nie elektrody '
                'odniesienia: granice skanu CV (sprawdzanie zakresu i domyślny potencjał w oknie CDL), '
                'potencjał skoku chronoamperometrii (potencjał w Chronopunktach i opisy tabel) '
                'oraz potencjał DC w EIS (opisy tabel). Nie jest stosowana żadna korekta.')

        return sequence_files

    def refresh_sample_in_model(self, sample):
        parent_item = None
        for row in range(self.model.rowCount()):
            item = self.model.item(row)
            if item and item.data(Qt.UserRole) == sample:
                parent_item = item
                break
        
        if not parent_item:
            parent_item = QStandardItem(f"{sample.sample_name}")
            parent_item.setData(sample, Qt.UserRole)
            self.model.appendRow(parent_item)
        
        parent_item.setRowCount(0)
        color = 'status_partial'
        
        process_status = [exp.isProcessed for exp in sample]
        if all(process_status):
            color = 'status_ok'
        elif any(process_status):
            color = 'status_partial'
        elif not all(process_status):
            color = 'status_bad'

        parent_item.setForeground(theme.color(color))      # colours from gui/theme.py
        for exp in sample.experiments:
            self.add_experiment_to_item(parent_item, exp)

    def add_experiment_to_item(self, parent_item, exp):
        child_name = QStandardItem(exp.file_name)
        child_class = QStandardItem(exp.__class__.__name__)
        child_id = QStandardItem(str(exp.id))
        child_name.setData(exp, Qt.UserRole)
        
        if hasattr(exp, 'processed_data'):
            child_name.setForeground(theme.color('status_ok'))

        parent_item.appendRow([child_name, child_class, child_id])

    def toggle_expand(self):
        if not self.expanded_all:
            self.tree_view.expandAll()
            self.expanded_all = True
        else:
            self.tree_view.collapseAll()
            self.expanded_all = False

    def filter_tree(self, text):
        self.proxy_model.setFilterFixedString(text)
        if text:
            self.tree_view.expandAll()
        else:
            self.tree_view.collapseAll()

    def get_selected_experiments(self):
        """Selected experiments; a selected sample contributes all of its experiments."""
        _, objects, _ = self._get_business_objects_from_selection()
        experiments = []
        for obj in objects:
            if isinstance(obj, Sample):
                experiments.extend(obj.experiments)
            else:
                experiments.append(obj)
        return experiments

    # ---- the state of the session: "Zapisz stan programu…", "Otwórz zapisany stan…" and the
    #      automatic copies (gui/session_backup.py) use the same three keys
    def session_state(self) -> dict:
        return {'samples': self.manager.samples,
                'analyses': self.analysis_manager.get_analyses(),
                'dict_of_experiments': self.manager.dict_of_experiments}

    def apply_session_state(self, restored_data_dict: dict):
        """Replace the measurements and the analyses with a saved state."""
        samples = restored_data_dict['samples']
        analyses = list(restored_data_dict['analyses'])
        dict_of_experiments = restored_data_dict['dict_of_experiments']
        self.manager.restore_experiments(samples, dict_of_experiments)

        # New files must get IDs that do not collide with the restored experiments,
        # otherwise they would overwrite them in manager.dict_of_experiments
        if dict_of_experiments:
            next_free_id = max(int(exp_id) for exp_id in dict_of_experiments) + 1
            self.loader.id_counter = max(self.loader.id_counter, next_free_id)

        # The manager now holds only the restored samples, so the tree must show only them
        self.model.removeRows(0, self.model.rowCount())
        for sample_obj in samples.values():
            self.refresh_sample_in_model(sample_obj)
        # the analyses are replaced too (they used to be added to the ones already there)
        self.analysis_manager.clear()
        self.analysis_manager.restore_analyses(analyses)

    def restore_pickle(self, pickle_obj_path):
        from gui.session_backup import load_session_file

        file_name = get_file(filter='Stan programu (*.pkl *.pkl.gz);;Wszystkie pliki (*)')
        if not file_name:
            return
        # automatic copies end with .pkl.gz; other names are read as .pkl, as before
        if not (file_name.name.endswith('.pkl') or file_name.name.endswith('.pkl.gz')):
            file_name = file_name.with_suffix('.pkl')
        self.apply_session_state(load_session_file(file_name))

    def save_to_pickle(self):
        import pickle
        from gui.session_backup import write_atomic

        filename = get_save_filename()
        if filename:
            # the same format as before; written to a temporary file first, then swapped in
            write_atomic(filename.with_suffix('.pkl'), pickle.dumps(self.session_state()))

