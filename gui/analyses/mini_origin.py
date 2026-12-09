import os
import re
import numpy as np
import pandas as pd

from PyQt5.QtWidgets import (
    QDialog, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QFileDialog,
    QTreeWidget, QTreeWidgetItem, QHeaderView, QAbstractItemView, QGroupBox, QFormLayout, QMessageBox,
    QColorDialog, QSplitter, QScrollArea, QFrame, QGridLayout, QTabWidget, QCheckBox, QRadioButton, QButtonGroup,
    QToolButton, QMenu
)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure
from matplotlib.ticker import MultipleLocator


from gui.plots.plot_style import PALETTE
from gui.export_headers import (SEPARATOR, file_label, old_format, quantity, sample_label, scaled_quantity,
                                 split_unit, unique_pairs, write_csv, write_table)
PALETA_DOMYSLNA = list(PALETTE)      # the same colours in every plot

# superscripts and units for the axis titles: (in the menu, what is inserted)
SYMBOLE_OSI = [
    ("x²", "²"),
    ("x⁻²", "⁻²"),
    ("x⁻¹", "⁻¹"),
    ("m²", "m²"),
    ("cm²", "cm²"),
    ("cm⁻²", "cm⁻²"),
    ("mV s⁻¹", "mV s⁻¹"),
]


def formatuj_tekst_osi(tekst):
    """
    Konwertuje zapis potęgowy (np. m^2, cm^-2, m2, cm2, s^-1) na indeksy górne
    z zachowaniem czcionki użytkownika (Arial / Times New Roman).
    """
    if not tekst:
        return ""
    t = str(tekst)
    # Zamiana typowych skrótów bez daszka w nawiasach/jednostkach
    mapa_jednostek = {
        "cm^-2": "cm⁻²",
        "cm-2": "cm⁻²",
        "/cm2": "/cm²",
        "cm^2": "cm²",
        "cm2": "cm²",
        "m^-2": "m⁻²",
        "m-2": "m⁻²",
        "/m2": "/m²",
        "m^2": "m²",
        "m2": "m²",
        "s^-1": "s⁻¹",
        "s-1": "s⁻¹",
        "^2": "²",
        "^3": "³",
        "^-1": "⁻¹",
        "^-2": "⁻²",
        "^-3": "⁻³",
    }
    for stary, nowy in mapa_jednostek.items():
        t = t.replace(stary, nowy)

    # Obsługa dowolnego zapisu ^{...} oraz _{...} przez \mathregular (zachowuje czcionkę Worda)
    t = re.sub(r"\^\{([^}]+)\}", r"$\\mathregular{^{\1}}$", t)
    t = re.sub(r"_\{([^}]+)\}", r"$\\mathregular{_{\1}}$", t)
    return t


def wyciagnij_xy_z_eksperymentu(exp):
    """Pobiera obrobione kolumny (X, Y) oraz opisy osi z obiektu Experiment."""
    xlabel, ylabel = "E_iR vs RHE [V]", "J_GEO [A/cm²]"

    if hasattr(exp, "get_plot_data"):
        try:
            res = exp.get_plot_data()
            if isinstance(res, list) and len(res) > 0:
                res = res[-1]
            if isinstance(res, pd.DataFrame) and res.shape[1] >= 2:
                num_df = res.select_dtypes(include=[np.number]).dropna()
                if num_df.shape[1] >= 2:
                    xlabel = str(num_df.columns[0])
                    ylabel = str(num_df.columns[1])
                    return num_df.iloc[:, 0].values.copy(), num_df.iloc[:, 1].values.copy(), xlabel, ylabel
            elif isinstance(res, tuple) and len(res) >= 2:
                return np.asarray(res[0], dtype=float).copy(), np.asarray(res[1], dtype=float).copy(), xlabel, ylabel
        except Exception:
            pass

    for attr in ["processed_data", "data", "df", "data_list"]:
        if hasattr(exp, attr):
            val = getattr(exp, attr)
            if isinstance(val, list) and len(val) > 0:
                val = val[-1]
            if isinstance(val, pd.DataFrame):
                num_df = val.select_dtypes(include=[np.number]).dropna()
                if num_df.shape[1] >= 2:
                    cols_up = {c.upper(): c for c in num_df.columns}
                    col_x = next((cols_up[k] for k in cols_up if any(w in k for w in ["RHE", "POTENTIAL", "VF", "E_"])), num_df.columns[0])
                    col_y = next((cols_up[k] for k in cols_up if any(w in k for w in ["GEO", "DENSITY", "CURRENT", "J_", "IM"]) and cols_up[k] != col_x), num_df.columns[1])
                    return num_df[col_x].values.copy(), num_df[col_y].values.copy(), str(col_x), str(col_y)

    if hasattr(exp, "process_data"):
        try:
            exp.process_data()
            if hasattr(exp, "data") and isinstance(exp.data, pd.DataFrame):
                num_df = exp.data.select_dtypes(include=[np.number]).dropna()
                if num_df.shape[1] >= 2:
                    return num_df.iloc[:, 0].values.copy(), num_df.iloc[:, 1].values.copy(), str(num_df.columns[0]), str(num_df.columns[1])
        except Exception:
            pass

    return np.array([]), np.array([]), xlabel, ylabel


# superscript characters and their plain form; Arial (and other fonts) have only ¹ ² ³ of them
_INDEKSY_GORNE = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-")
_SAME_W_CZCIONCE = set("¹²³")


def tekst_do_wykresu(tekst):
    """
    An axis title or plot title as drawn: formatuj_tekst_osi, and superscripts the font does not have
    (e.g. the minus of "cm⁻²", "s⁻¹") as $\\mathregular{^{-2}}$ in the font of the plot; without it
    the plot showed an empty box in their place. The text in the fields is not changed.
    """
    t = formatuj_tekst_osi(tekst)
    if "$" in str(tekst or ""):                         # the user's own mathtext: left as it was
        return t
    czesci = t.split("$")
    for i in range(0, len(czesci), 2):                  # only outside the $…$ made of ^{…} and _{…}
        czesci[i] = re.sub(
            r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+",
            lambda m: m.group(0) if set(m.group(0)) <= _SAME_W_CZCIONCE
            else "$\\mathregular{^{" + m.group(0).translate(_INDEKSY_GORNE) + "}}$",
            czesci[i])
    return "$".join(czesci)


def etykieta_osi(kolumna, exp=None):
    """Default axis title of a column, from gui/plots/plot_units (in the form the label fields take)."""
    from gui.plots.plot_units import quantity_of, editable_label
    wielkosc = quantity_of(str(kolumna), exp)
    if not wielkosc.unit:                       # a column plot_units does not know
        return formatuj_tekst_osi(kolumna)
    return editable_label(wielkosc)


def _parsuj_liczbe(tekst):
    t = str(tekst).strip().replace(",", ".")
    if not t or t in ["-", ".", "+."]:
        return None
    try:
        val = float(t)
        return val if np.isfinite(val) else None
    except ValueError:
        return None


class MiniOriginDialog(QDialog):
    """Mini Origin z obsługą indeksów górnych (m², cm⁻²), skali osi, średniej z tłem i eksportu 1:1."""

    def __init__(self, selected_experiments=None, manager=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Mini Origin")
        from gui.analyses.analysis_frame import fit_to_screen
        fit_to_screen(self, 1400, 860)
        self.setWindowFlags(self.windowFlags() | Qt.WindowMinMaxButtonsHint | Qt.WindowCloseButtonHint)

        self.manager = manager
        self.serie = []
        self._blokuj_odswiezanie = True
        self._ostatnie_pole_osi = None

        self._wczytaj_zaznaczone_eksperymenty(selected_experiments or [])
        self._zbuduj_interfejs()

        self._blokuj_odswiezanie = False
        self.odswiez_wykres()

    def _wczytaj_zaznaczone_eksperymenty(self, obiekty):
        lista_exp = []
        for obj in obiekty:
            if hasattr(obj, "experiments"):
                lista_exp.extend(obj.experiments)
            else:
                lista_exp.append(obj)

        self.domyslny_xlabel = "E_iR vs RHE [V]"
        self.domyslny_ylabel = "J_GEO [A/cm²]"

        for idx, exp in enumerate(lista_exp):
            x, y, xl, yl = wyciagnij_xy_z_eksperymentu(exp)
            if len(x) == 0:
                continue
            # axis titles as in the main window (plot_units): "E vs odn." without a reference
            # potential, "j_{GEO} [A/cm²]"; unknown columns keep their own name
            self.domyslny_xlabel = etykieta_osi(xl, exp)
            self.domyslny_ylabel = etykieta_osi(yl, exp)

            grupa_probki = getattr(exp, "user_tag", "") or "Próbka"
            nazwa = getattr(exp, "user_tag", "") or getattr(exp, "file_name", f"Krzywa_{idx+1}")
            # label in the exported file: "Próbka – plik bez .DTA" (the tag instead of the sample)
            plik = getattr(exp, "file_path", "") or getattr(exp, "file_name", f"Krzywa_{idx+1}")
            etykieta = SEPARATOR.join([sample_label(getattr(exp, "folder", "") or "Próbka", getattr(exp, "user_tag", "")),
                                       file_label(plik)])
            if self.manager is not None:
                try:
                    sample = self.manager.find_sample(exp)
                    if sample and getattr(sample, "sample_name", ""):
                        base_sample = os.path.basename(sample.sample_name)
                        grupa_probki = getattr(sample, "user_tag", "") or base_sample
                        nazwa = f"{base_sample} - {getattr(exp, 'file_name', '')}"
                        etykieta = SEPARATOR.join([sample_label(base_sample, getattr(sample, "user_tag", "")),
                                                   file_label(plik)])
                except Exception:
                    pass

            self.serie.append({
                "nazwa": str(nazwa),
                "grupa": str(grupa_probki),
                "x": x,
                "y": y,
                "kolor": PALETA_DOMYSLNA[idx % len(PALETA_DOMYSLNA)],
                "styl_linii": "-",
                "grubosc": 1.8,
                "widoczna": True,
                "ma_obszar": False,
                "y_std": None,
                "y_sem": None,
                "y_min": None,
                "y_max": None,
                # for the headers of the exported file (not used in the plot)
                "kol_x": xl,
                "kol_y": yl,
                "etykieta": etykieta,
                "nazwa_domyslna": str(nazwa),
            })

    def _zbuduj_interfejs(self):
        main_layout = QVBoxLayout(self)
        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter, 1)

        # ================= LEWY PANEL USTAWIEŃ (PRZEWIJANY) =================
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_scroll.setFrameShape(QFrame.NoFrame)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_scroll.setWidget(left_widget)

        # 1. Krzywe: table (visible, colour, name in the legend, line); a mean has its curves under it
        grp_krzywe = QGroupBox("Krzywe")
        v_krzywe = QVBoxLayout(grp_krzywe)

        self.drzewo_krzywych = QTreeWidget()
        self.drzewo_krzywych.setColumnCount(4)
        self.drzewo_krzywych.setHeaderLabels(["", "Kolor", "Nazwa w legendzie", "Linia"])
        naglowek = self.drzewo_krzywych.headerItem()
        naglowek.setToolTip(0, "Widoczna na wykresie")
        naglowek.setToolTip(1, "Kliknij kwadrat, aby zmienić kolor krzywej (i obszaru błędu średniej)")
        naglowek.setToolTip(2, "Dwuklik: zmiana nazwy w legendzie")
        naglowek.setToolTip(3, "Styl i grubość linii: zmień pod tabelą")
        self.drzewo_krzywych.setTreePosition(2)              # the curves of a mean indented in the name column
        self.drzewo_krzywych.setRootIsDecorated(True)
        self.drzewo_krzywych.setUniformRowHeights(True)
        self.drzewo_krzywych.setEditTriggers(QAbstractItemView.NoEditTriggers)   # only the name, by double click
        self.drzewo_krzywych.setIconSize(QSize(36, 14))
        h = self.drzewo_krzywych.header()
        h.setStretchLastSection(False)
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        h.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.drzewo_krzywych.setMinimumHeight(150)
        self.drzewo_krzywych.currentItemChanged.connect(lambda item, _poprzedni: self.wybrano_krzywa(self._indeks_wiersza(item)))
        self.drzewo_krzywych.itemChanged.connect(self.zmieniono_wiersz_krzywej)
        self.drzewo_krzywych.itemClicked.connect(self.kliknieto_wiersz_krzywej)
        self.drzewo_krzywych.itemDoubleClicked.connect(self.dwuklik_wiersza_krzywej)
        self.drzewo_krzywych.itemCollapsed.connect(lambda item: self._zwiniete.add(id(self._seria_wiersza(item))))
        self.drzewo_krzywych.itemExpanded.connect(lambda item: self._zwiniete.discard(id(self._seria_wiersza(item))))
        self._zwiniete = set()                                 # means whose curves are hidden in the table
        v_krzywe.addWidget(self.drzewo_krzywych)

        h_mean_btns = QHBoxLayout()
        btn_add_mean = QPushButton("Średnia z widocznych")
        btn_add_mean.setToolTip("Średnia i obszar błędu z krzywych widocznych na wykresie (co najmniej 2);\n"
                                "te krzywe zostają ukryte i trafiają pod średnią w tabeli")
        btn_add_mean.clicked.connect(self.utworz_srednia_z_zaznaczonych)
        btn_auto_group_mean = QPushButton("Średnia każdej próbki")
        btn_auto_group_mean.setToolTip("Osobna średnia z krzywych każdej próbki (wg folderu albo tagu)")
        btn_auto_group_mean.clicked.connect(self.utworz_srednie_wg_probek)
        h_mean_btns.addWidget(btn_add_mean)
        h_mean_btns.addWidget(btn_auto_group_mean)
        v_krzywe.addLayout(h_mean_btns)

        h_sel_btns = QHBoxLayout()
        btn_sel_all = QPushButton("Pokaż wszystkie")
        btn_sel_all.clicked.connect(lambda: self.ustaw_widocznosc_wszystkich(True))
        btn_unsel_all = QPushButton("Ukryj wszystkie")
        btn_unsel_all.clicked.connect(lambda: self.ustaw_widocznosc_wszystkich(False))
        btn_del_cur = QPushButton("Usuń zaznaczoną")
        btn_del_cur.setToolTip("Usuń z okna krzywą zaznaczoną w tabeli (pomiar w programie zostaje)")
        btn_del_cur.clicked.connect(self.usun_wybrana_krzywa)
        h_sel_btns.addWidget(btn_sel_all)
        h_sel_btns.addWidget(btn_unsel_all)
        h_sel_btns.addWidget(btn_del_cur)
        v_krzywe.addLayout(h_sel_btns)

        # the line of the curve selected in the table
        h_linia = QHBoxLayout()
        h_linia.addWidget(QLabel("Zaznaczona:"))
        self.cmb_line_style = QComboBox()
        self.cmb_line_style.addItems(["Ciągła (-)", "Przerywana (--)", "Kropkowana (:)", "Kreska-kropka (-.)"])
        self.cmb_line_style.setToolTip("Styl linii zaznaczonej krzywej")
        self.cmb_line_style.currentIndexChanged.connect(self.zapisz_ustawienia_krzywej)
        h_linia.addWidget(self.cmb_line_style, 1)

        self.spn_line_width = QDoubleSpinBox()
        self.spn_line_width.setRange(0.5, 6.0)
        self.spn_line_width.setSingleStep(0.25)
        self.spn_line_width.setValue(1.8)
        self.spn_line_width.setToolTip("Grubość linii zaznaczonej krzywej")
        self.spn_line_width.valueChanged.connect(self.zapisz_ustawienia_krzywej)
        h_linia.addWidget(self.spn_line_width)

        btn_kolor = QPushButton("Kolor…")
        btn_kolor.setToolTip("Kolor zaznaczonej krzywej (i obszaru błędu średniej); także klik na kwadracie w tabeli")
        btn_kolor.clicked.connect(self.zmien_kolor)
        h_linia.addWidget(btn_kolor)
        v_krzywe.addLayout(h_linia)
        left_layout.addWidget(grp_krzywe)

        # Settings in tabs under the table: Osie, Legenda, Obszar błędu, Wygląd
        self.karty = QTabWidget()
        self.karty.setDocumentMode(True)

        # --- Osie: titles, range and step, unit of Y, title of the plot
        karta_osie = QWidget()
        v_axes = QVBoxLayout(karta_osie)
        f_axes = QFormLayout()

        # each axis title with its own button of symbols: the symbol goes into that field
        self.inp_xlabel = QLineEdit(getattr(self, "domyslny_xlabel", "E_iR vs RHE [V]"))
        self.inp_xlabel.textChanged.connect(self.odswiez_wykres)
        self.inp_xlabel. selectionChanged.connect(lambda: setattr(self, "_ostatnie_pole_osi", self.inp_xlabel))
        self.inp_xlabel.textEdited.connect(lambda _: setattr(self, "_ostatnie_pole_osi", self.inp_xlabel))
        self.btn_symbole_x = self._przycisk_symboli(self.inp_xlabel)
        f_axes.addRow("Oś X:", self._pole_z_symbolami(self.inp_xlabel, self.btn_symbole_x))

        self.inp_ylabel = QLineEdit(getattr(self, "domyslny_ylabel", "J_GEO [A/cm²]"))
        self.inp_ylabel.textChanged.connect(self.odswiez_wykres)
        self.inp_ylabel.selectionChanged.connect(lambda: setattr(self, "_ostatnie_pole_osi", self.inp_ylabel))
        self.inp_ylabel.textEdited.connect(lambda _: setattr(self, "_ostatnie_pole_osi", self.inp_ylabel))
        self. _ostatnie_pole_osi = self.inp_ylabel
        self.btn_symbole_y = self._przycisk_symboli(self.inp_ylabel)
        f_axes.addRow("Oś Y:", self._pole_z_symbolami(self.inp_ylabel, self.btn_symbole_y))
        v_axes.addLayout(f_axes)
        lbl_hint = QLabel("<small>Indeks górny: przycisk obok pola albo zapis m^2, cm^-2; dolny: j_{GEO}.</small>")
        v_axes.addWidget(lbl_hint)

        # range of X and Y and the step of the ticks (empty = Auto)
        grid_scale = QGridLayout()
        grid_scale.addWidget(QLabel("<b>Od</b>"), 0, 1)
        grid_scale.addWidget(QLabel("<b>Do</b>"), 0, 2)
        grid_scale.addWidget(QLabel("<b>Co ile</b>"), 0, 3)

        self.inp_xmin = QLineEdit()
        self.inp_xmin.setPlaceholderText("Auto")
        self.inp_xmax = QLineEdit()
        self.inp_xmax.setPlaceholderText("Auto")
        self.inp_xstep = QLineEdit()
        self.inp_xstep.setPlaceholderText("Auto")

        self.inp_ymin = QLineEdit()
        self.inp_ymin.setPlaceholderText("Auto")
        self.inp_ymax = QLineEdit()
        self.inp_ymax.setPlaceholderText("Auto")
        self.inp_ystep = QLineEdit()
        self.inp_ystep.setPlaceholderText("Auto")

        for w in [self.inp_xmin, self.inp_xmax, self.inp_xstep, self.inp_ymin, self.inp_ymax, self.inp_ystep]:
            w.textChanged.connect(self.odswiez_wykres)
        self.inp_xstep.setToolTip("Odstęp podziałki osi X, np. 0.5 (puste: automatycznie)")
        self.inp_ystep.setToolTip("Odstęp podziałki osi Y, np. 0.2 (puste: automatycznie)")

        grid_scale.addWidget(QLabel("X:"), 1, 0)
        grid_scale.addWidget(self.inp_xmin, 1, 1)
        grid_scale.addWidget(self.inp_xmax, 1, 2)
        grid_scale.addWidget(self.inp_xstep, 1, 3)

        grid_scale.addWidget(QLabel("Y:"), 2, 0)
        grid_scale.addWidget(self.inp_ymin, 2, 1)
        grid_scale.addWidget(self.inp_ymax, 2, 2)
        grid_scale.addWidget(self.inp_ystep, 2, 3)
        v_axes.addLayout(grid_scale)

        h_scale_btns = QHBoxLayout()
        btn_fill_bounds = QPushButton("Weź zakres z wykresu")
        btn_fill_bounds.setToolTip("Wpisz w pola zakres widoczny teraz na wykresie (np. po powiększeniu lupą)")
        btn_fill_bounds.clicked.connect(self.pobierz_obecny_zakres_osi)
        btn_reset_bounds = QPushButton("Auto")
        btn_reset_bounds.setToolTip("Wyczyść pola zakresu i podziałki: wykres dobierze je sam")
        btn_reset_bounds.clicked.connect(self.resetuj_zakres_osi)
        h_scale_btns.addWidget(btn_fill_bounds)
        h_scale_btns.addWidget(btn_reset_bounds)
        h_scale_btns.addStretch()
        v_axes.addLayout(h_scale_btns)

        # unit of Y: the former scale 1× / 1000× (A → mA), also in the X/Y export
        f_unit = QFormLayout()
        jednostka = self._jednostka_y()
        if jednostka.startswith("A"):
            teksty = (jednostka, "m" + jednostka)
            podpowiedz = f"Wartości Y w {jednostka} (jak w pomiarze) albo ×1000 w m{jednostka}"
        else:
            teksty = ("1×", "1000×")
            podpowiedz = "Wartości Y jak w pomiarze albo pomnożone przez 1000"
        h_unit = QHBoxLayout()
        self.grp_y_mult = QButtonGroup(self)
        for idx, tekst in enumerate(teksty):
            radio = QRadioButton(tekst)
            radio.setToolTip(podpowiedz + ".\nTak samo na wykresie, w obszarze błędu i w eksporcie X i Y.")
            self.grp_y_mult.addButton(radio, idx)
            h_unit.addWidget(radio)
        h_unit.addStretch()
        self.grp_y_mult.button(0).setChecked(True)
        self.grp_y_mult.buttonToggled.connect(
            lambda radio, wlaczony: wlaczony and self.zmieniono_mnoznik_y(self.grp_y_mult.id(radio)))
        f_unit.addRow("Jednostka Y:", h_unit)

        self.inp_title = QLineEdit("")
        self.inp_title.setPlaceholderText("bez tytułu")
        self.inp_title.textChanged.connect(self.odswiez_wykres)
        f_unit.addRow("Tytuł wykresu:", self.inp_title)
        v_axes.addLayout(f_unit)
        v_axes.addStretch()
        self.karty.addTab(karta_osie, "Osie")

        # --- Legenda: on / off and where
        karta_legenda = QWidget()
        f_leg = QFormLayout(karta_legenda)
        self.chk_legenda = QCheckBox("Pokaż legendę")
        self.chk_legenda.setChecked(True)
        self.chk_legenda.toggled.connect(self.odswiez_wykres)
        f_leg.addRow(self.chk_legenda)
        self.cmb_legend_loc = QComboBox()
        self.cmb_legend_loc.addItems([
            "Automatycznie (najlepsze miejsce)",
            "Lewy górny róg",
            "Prawy górny róg",
            "Lewy dolny róg",
            "Prawy dolny róg",
        ])
        self.cmb_legend_loc.currentIndexChanged.connect(self.odswiez_wykres)
        self.chk_legenda.toggled.connect(self.cmb_legend_loc.setEnabled)
        f_leg.addRow("Położenie:", self.cmb_legend_loc)
        f_leg.addRow(QLabel("<small>Nazwy: w tabeli krzywych (dwuklik). Rozmiar czcionki: karta Wygląd.</small>"))
        self.karty.addTab(karta_legenda, "Legenda")

        # --- Obszar błędu średniej (fill_between)
        karta_obszar = QWidget()
        f_mean = QFormLayout(karta_obszar)
        self.cmb_obszar_typ = QComboBox()
        self.cmb_obszar_typ.addItems([
            "±SD (odchylenie standardowe)",
            "Min–max (obwiednia)",
            "±SE (błąd standardowy)",
            "Brak (sama linia średniej)"
        ])
        self.cmb_obszar_typ.currentIndexChanged.connect(self.odswiez_wykres)
        f_mean.addRow("Rodzaj:", self.cmb_obszar_typ)

        self.spn_alpha = QDoubleSpinBox()
        self.spn_alpha.setRange(0.05, 0.85)
        self.spn_alpha.setSingleStep(0.05)
        self.spn_alpha.setValue(0.25)
        self.spn_alpha.setToolTip("0.05: prawie przezroczysty, 0.85: prawie pełny kolor")
        self.spn_alpha.valueChanged.connect(self.odswiez_wykres)
        f_mean.addRow("Krycie obszaru:", self.spn_alpha)
        f_mean.addRow(QLabel("<small>Dotyczy średnich (przyciski pod tabelą krzywych).</small>"))
        self.karty.addTab(karta_obszar, "Obszar błędu")

        # --- Wygląd: fonts (pt), grid and the size in Word: the common panel (gui/plots/plot_style.py)
        from gui.plots.plot_style import PlotStylePanel
        self.style_panel = PlotStylePanel("", with_size=True)
        self.style_panel.setFlat(True)
        self.style_panel.setToolTip("Wspólne z innymi oknami; szerokość i wysokość to rozmiar wykresu w Wordzie")
        self.style_panel.changed.connect(self.odswiez_wykres)
        # the former names of the controls, kept for code that uses them
        self.cmb_font_family = self.style_panel.family
        self.cmb_font_style = self.style_panel.label_style
        self.cmb_tick_style = self.style_panel.tick_style
        self.spn_label_pt = self.style_panel.label_pt
        self.spn_tick_pt = self.style_panel.tick_pt
        self.spn_legend_pt = self.style_panel.legend_pt
        self.spn_width_cm = self.style_panel.width_cm
        self.spn_height_cm = self.style_panel.height_cm
        self.cmb_grid = self.style_panel.grid
        self.karty.addTab(self.style_panel, "Wygląd")

        left_layout.addWidget(self.karty)

        # 6. Przyciski zapisu
        btn_save_excel = QPushButton("Eksportuj X i Y…")
        btn_save_excel.setToolTip("Kolumny X i Y widocznych krzywych (z obszarem błędu średnich) do Excela albo CSV,\n"
                                  "np. dla LabPlot; wartości Y w wybranej jednostce Y")
        btn_save_excel.clicked.connect(self.eksportuj_xy_do_pliku)

        btn_save_img = QPushButton("Zapisz wykres…")
        btn_save_img.setToolTip('Domyślnie w skali 1:1 (szerokość i wysokość z panelu), PNG 300 DPI,\n'
                                'z przyciętymi białymi marginesami; także PDF, SVG i inne formaty')
        btn_save_img.clicked.connect(self.zapisz_obrazek)
        self.btn_save_excel, self.btn_save_img = btn_save_excel, btn_save_img

        left_layout.addStretch()
        # the settings column is as wide as its content; it scrolls only up and down
        left_scroll.setMinimumWidth(left_widget.sizeHint().width() + left_scroll.verticalScrollBar().sizeHint().width())
        splitter.addWidget(left_scroll)

        # ================= PRAWY PANEL WYKRESU (WYŚRODKOWANA KARTKA 1:1) =================
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        self.fig = Figure(figsize=(15.0 / 2.54, 10.0 / 2.54), dpi=100, facecolor="white")
        self.canvas = FigureCanvas(self.fig)
        # the common "Zapisz wykres…" (the button and the toolbar diskette): by default the size
        # from the panel (1:1) with the white margins cut, the plot drawn anew for the file
        self.canvas.save_name = 'Wykres_MiniOrigin'
        self.canvas.save_defaults = lambda: {'size_cm': (self.spn_width_cm.value(), self.spn_height_cm.value()),
                                             'trim': True}
        self.canvas.export_figure = self.figura_do_pliku
        self.ax = self.fig.add_subplot(111)
        from gui.plots.plotting_area import AnalysisPlotToolbar
        self.toolbar = AnalysisPlotToolbar(self.canvas, self)

        self.canvas_scroll = QScrollArea()
        self.canvas_scroll.setWidgetResizable(False)
        self.canvas_scroll.setAlignment(Qt.AlignCenter)
        self.canvas_scroll.setStyleSheet("QScrollArea { background-color: #E2E8F0; border: 1px solid #CBD5E1; }")
        self.canvas_scroll.setWidget(self.canvas)

        right_layout.addWidget(self.toolbar)
        right_layout.addWidget(self.canvas_scroll)
        splitter.addWidget(right_widget)
        splitter.setStretchFactor(1, 1)

        # Common frame: the save buttons in one row at the bottom, the figure highlighted
        from gui.analyses.analysis_frame import ButtonRow
        self.buttons = ButtonRow(self, primary=[btn_save_img], secondary=[btn_save_excel])
        main_layout.addLayout(self.buttons)

        self._odswiez_liste_widget()
        if self.serie:
            self._zaznacz_serie(0)

    def _przycisk_symboli(self, pole):
        """A button with the list of symbols; the chosen one is inserted into pole at the cursor."""
        przycisk = QToolButton()
        przycisk.setText("x²")
        przycisk.setToolTip("Wstaw indeks górny lub jednostkę w miejscu kursora")
        przycisk.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(przycisk)
        for symbol, tekst_wstaw in SYMBOLE_OSI:
            menu.addAction(symbol, lambda t=tekst_wstaw: self.wstaw_symbol(pole, t))
        przycisk.setMenu(menu)
        return przycisk

    @staticmethod
    def _pole_z_symbolami(pole, przycisk):
        wiersz = QHBoxLayout()
        wiersz.setContentsMargins(0, 0, 0, 0)
        wiersz.addWidget(pole, 1)
        wiersz.addWidget(przycisk)
        return wiersz

    def wstaw_symbol(self, pole, tekst_do_wstawienia):
        """Insert a symbol into the given axis title, at the cursor."""
        self._ostatnie_pole_osi = pole
        pole.insert(tekst_do_wstawienia)
        pole.setFocus()
        self.odswiez_wykres()

    def wstaw_symbol_do_opisu(self, tekst_do_wstawienia):
        """The former way: into the axis title clicked last (Y when none)."""
        pole = self._ostatnie_pole_osi if self._ostatnie_pole_osi is not None else self.inp_ylabel
        pole.insert(tekst_do_wstawienia)
        pole.setFocus()
        self.odswiez_wykres()

    # -------------------------------------------------------------------------
    # OBSŁUGA ZAKRESÓW OSI X / Y
    # -------------------------------------------------------------------------
    def pobierz_obecny_zakres_osi(self):
        if self.ax is None:
            return
        self._blokuj_odswiezanie = True
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        self.inp_xmin.setText(f"{x0:.4g}")
        self.inp_xmax.setText(f"{x1:.4g}")
        self.inp_ymin.setText(f"{y0:.4g}")
        self.inp_ymax.setText(f"{y1:.4g}")
        self._blokuj_odswiezanie = False
        self.odswiez_wykres()

    def resetuj_zakres_osi(self):
        self._blokuj_odswiezanie = True
        for w in [self.inp_xmin, self.inp_xmax, self.inp_xstep, self.inp_ymin, self.inp_ymax, self.inp_ystep]:
            w.clear()
        self._blokuj_odswiezanie = False
        self.odswiez_wykres()

    # -------------------------------------------------------------------------
    # OBLICZANIE ŚREDNIEJ I CIENIOWANEGO OBSZARU TŁA (FILL_BETWEEN)
    # -------------------------------------------------------------------------
    def _oblicz_srednia_dla_listy_serii(self, wybrane_serie, nazwa_nowej, kolor):
        poprawne = [s for s in wybrane_serie if len(s["x"]) >= 2]
        if not poprawne:
            return None

        xs_sorted, ys_sorted = [], []
        for s in poprawne:
            x_arr = np.asarray(s["x"], dtype=float)
            y_arr = np.asarray(s["y"], dtype=float)
            order = np.argsort(x_arr)
            xs_sorted.append(x_arr[order])
            ys_sorted.append(y_arr[order])

        x_min = max(np.min(x) for x in xs_sorted)
        x_max = min(np.max(x) for x in xs_sorted)
        if x_min >= x_max:
            x_min = min(np.min(x) for x in xs_sorted)
            x_max = max(np.max(x) for x in xs_sorted)

        n_pts = max(len(x) for x in xs_sorted)
        x_common = np.linspace(x_min, x_max, n_pts)

        y_matrix = np.vstack([np.interp(x_common, x, y) for x, y in zip(xs_sorted, ys_sorted)])
        y_mean = np.nanmean(y_matrix, axis=0)
        ddof = 1 if len(poprawne) > 1 else 0
        y_std = np.nanstd(y_matrix, axis=0, ddof=ddof)
        y_sem = y_std / np.sqrt(len(poprawne))
        y_min = np.nanmin(y_matrix, axis=0)
        y_max = np.nanmax(y_matrix, axis=0)

        return {
            "nazwa": nazwa_nowej,
            "grupa": "Średnia",
            "x": x_common,
            "y": y_mean,
            "kolor": kolor,
            "styl_linii": "-",
            "grubosc": max(2.2, self.spn_line_width.value()),
            "widoczna": True,
            "ma_obszar": True,
            "y_std": y_std,
            "y_sem": y_sem,
            "y_min": y_min,
            "y_max": y_max,
            # quantities of the averaged curves, for the headers of the exported file
            "kol_x": poprawne[0].get("kol_x"),
            "kol_y": poprawne[0].get("kol_y"),
        }

    def utworz_srednia_z_zaznaczonych(self):
        widoczne = [s for s in self.serie if s.get("widoczna", True) and not s.get("ma_obszar", False)]
        if len(widoczne) < 2:
            QMessageBox.information(
                self, "Zbyt mało krzywych",
                "Zaznacz na liście co najmniej 2 pojedyncze krzywe, aby wyliczyć z nich średnią i obszar tła."
            )
            return

        wspolna_grupa = widoczne[0].get("grupa", "Średnia")
        nazwa_sredniej = f"{wspolna_grupa} (Średnia n={len(widoczne)})"
        kolor = widoczne[0]["kolor"]

        nowa_seria = self._oblicz_srednia_dla_listy_serii(widoczne, nazwa_sredniej, kolor)
        if nowa_seria is None:
            return

        for s in widoczne:
            s["widoczna"] = False

        nowa_seria["zrodla"] = list(widoczne)          # shown under the mean in the table
        self.serie.append(nowa_seria)
        self._odswiez_liste_widget()
        self._zaznacz_serie(len(self.serie) - 1)
        self.odswiez_wykres()

    def utworz_srednie_wg_probek(self):
        surowe = [s for s in self.serie if not s.get("ma_obszar", False)]
        if not surowe:
            return

        grupy = {}
        for s in surowe:
            klucz = s.get("grupa", "Próbka")
            grupy.setdefault(klucz, []).append(s)

        dodano = 0
        for idx_g, (nazwa_grupy, lista_s) in enumerate(grupy.items()):
            if len(lista_s) < 1:
                continue
            kolor = PALETA_DOMYSLNA[idx_g % len(PALETA_DOMYSLNA)]
            nowa = self._oblicz_srednia_dla_listy_serii(
                lista_s, f"{nazwa_grupy} (Średnia n={len(lista_s)})", kolor
            )
            if nowa is not None:
                for s in lista_s:
                    s["widoczna"] = False
                nowa["zrodla"] = list(lista_s)          # shown under the mean in the table
                self.serie.append(nowa)
                dodano += 1

        if dodano > 0:
            self._odswiez_liste_widget()
            self._zaznacz_serie(len(self.serie) - 1)
            self.odswiez_wykres()

    # -------------------------------------------------------------------------
    # ZARZĄDZANIE LISTĄ KRZYWYCH
    # -------------------------------------------------------------------------
    def ustaw_widocznosc_wszystkich(self, stan):
        for s in self.serie:
            s["widoczna"] = bool(stan)
        self._odswiez_liste_widget()
        self.odswiez_wykres()

    def usun_wybrana_krzywa(self):
        row = self._indeks_wiersza(self.drzewo_krzywych.currentItem())
        if 0 <= row < len(self.serie):
            del self.serie[row]
            self._odswiez_liste_widget()
            if self.serie:
                self._zaznacz_serie(min(row, len(self.serie) - 1))
            self.odswiez_wykres()

    # ---- the table of curves --------------------------------------------------------------------
    STYLE_QT = {"-": Qt.SolidLine, "--": Qt.DashLine, ":": Qt.DotLine, "-.": Qt.DashDotLine}

    @staticmethod
    def _ikona_koloru(kolor):
        pixmap = QPixmap(14, 14)
        pixmap.fill(QColor(kolor))
        painter = QPainter(pixmap)
        painter.setPen(QColor("#64748B"))
        painter.drawRect(0, 0, 13, 13)
        painter.end()
        return QIcon(pixmap)

    def _ikona_linii(self, s):
        """The line as on the plot: colour, style and width (thicker lines drawn thicker)."""
        pixmap = QPixmap(36, 14)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(s["kolor"]))
        pen.setWidthF(max(1.0, min(5.0, float(s["grubosc"]))))
        pen.setStyle(self.STYLE_QT.get(s["styl_linii"], Qt.SolidLine))
        pen.setCapStyle(Qt.FlatCap)
        painter.setPen(pen)
        painter.drawLine(2, 7, 34, 7)
        painter.end()
        return QIcon(pixmap)

    def _zrodla(self, s):
        """The curves of a mean that are still in the window."""
        return [z for z in s.get("zrodla", []) if any(z is t for t in self.serie)]

    def _indeks_serii(self, seria):
        return next((i for i, s in enumerate(self.serie) if s is seria), -1)

    def _indeks_wiersza(self, item):
        if item is None:
            return -1
        indeks = item.data(0, Qt.UserRole)
        return indeks if isinstance(indeks, int) else -1

    def _seria_wiersza(self, item):
        row = self._indeks_wiersza(item)
        return self.serie[row] if 0 <= row < len(self.serie) else None

    def _wiersz(self, row):
        """A table row of the curve self.serie[row]."""
        item = QTreeWidgetItem()
        item.setData(0, Qt.UserRole, row)
        item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable | Qt.ItemIsEditable)
        self._wypelnij_wiersz(item)
        return item

    def _wypelnij_wiersz(self, item):
        """Tick, colour, name and line of a row from its curve."""
        s = self._seria_wiersza(item)
        item.setCheckState(0, Qt.Checked if s.get("widoczna", True) else Qt.Unchecked)
        item.setIcon(1, self._ikona_koloru(s["kolor"]))
        item.setText(2, s["nazwa"])
        item.setIcon(3, self._ikona_linii(s))
        item.setText(3, f"{float(s['grubosc']):g}")
        if s.get("ma_obszar", False):
            font = item.font(2)
            font.setBold(True)
            item.setFont(2, font)
            n = len(self._zrodla(s))
            item.setToolTip(2, "Średnia z obszarem błędu" + (f"; pod nią {n} krzywe, z których powstała" if n else ""))
        # hidden: grey name
        item.setForeground(2, QColor("#94A3B8") if not s.get("widoczna", True) else self.drzewo_krzywych.palette().text())

    def _wszystkie_wiersze(self):
        drzewo = self.drzewo_krzywych
        wiersze = []
        for i in range(drzewo.topLevelItemCount()):
            item = drzewo.topLevelItem(i)
            wiersze.append(item)
            wiersze.extend(item.child(j) for j in range(item.childCount()))
        return wiersze

    def _odswiez_wiersze_serii(self, row):
        """The rows of one curve (two, when it is under two means) after a change, without building
        the table anew: the row that sent the signal stays."""
        self.drzewo_krzywych.blockSignals(True)
        for item in self._wszystkie_wiersze():
            if self._indeks_wiersza(item) == row:
                self._wypelnij_wiersz(item)
        self.drzewo_krzywych.blockSignals(False)

    def _odswiez_liste_widget(self):
        """The table anew from self.serie: every curve once; the curves of a mean under it."""
        drzewo = self.drzewo_krzywych
        biezaca = self._seria_wiersza(drzewo.currentItem())
        drzewo.blockSignals(True)
        drzewo.clear()
        pod_srednia = {id(z) for s in self.serie for z in self._zrodla(s)}
        for row, s in enumerate(self.serie):
            if id(s) in pod_srednia:
                continue
            item = self._wiersz(row)
            drzewo.addTopLevelItem(item)
            for z in self._zrodla(s):
                item.addChild(self._wiersz(self._indeks_serii(z)))
            item.setExpanded(id(s) not in self._zwiniete)
        if biezaca is not None:
            self._zaznacz_serie(self._indeks_serii(biezaca), sygnaly=False)
        drzewo.blockSignals(False)

    def _zaznacz_serie(self, row, sygnaly=True):
        """Select the row of self.serie[row] (the first one, if the curve is under two means). With the
        signals of the table blocked the fields of the line are filled here."""
        cel = next((item for item in self._wszystkie_wiersze() if self._indeks_wiersza(item) == row), None)
        if cel is None:
            return
        self.drzewo_krzywych.setCurrentItem(cel)
        if not sygnaly:
            self.wybrano_krzywa(row)

    def zmieniono_wiersz_krzywej(self, item, column):
        """The tick (visible) or the name typed in the table."""
        row = self._indeks_wiersza(item)
        if self._blokuj_odswiezanie or not 0 <= row < len(self.serie):
            return
        s = self.serie[row]
        if column == 0:
            s["widoczna"] = (item.checkState(0) == Qt.Checked)
        elif column == 2:
            s["nazwa"] = item.text(2).strip() or s["nazwa"]
        else:
            return
        self._odswiez_wiersze_serii(row)
        self.odswiez_wykres()

    def zmieniono_widocznosc_krzywej(self, item):
        """The former name: the tick of a row."""
        self.zmieniono_wiersz_krzywej(item, 0)

    def kliknieto_wiersz_krzywej(self, item, column):
        if column == 1:                                     # the colour square
            self.drzewo_krzywych.setCurrentItem(item)
            self.zmien_kolor()

    def dwuklik_wiersza_krzywej(self, item, column):
        if column == 2:
            self.drzewo_krzywych.editItem(item, 2)

    def wybrano_krzywa(self, row):
        if row < 0 or row >= len(self.serie):
            return
        s = self.serie[row]
        self._blokuj_odswiezanie = True
        self.spn_line_width.setValue(float(s["grubosc"]))
        mapa_odwrotna = {"-": 0, "--": 1, ":": 2, "-.": 3}
        self.cmb_line_style.setCurrentIndex(mapa_odwrotna.get(s["styl_linii"], 0))
        self._blokuj_odswiezanie = False

    def zapisz_ustawienia_krzywej(self):
        if self._blokuj_odswiezanie:
            return
        row = self._indeks_wiersza(self.drzewo_krzywych.currentItem())
        if row < 0 or row >= len(self.serie):
            return
        mapa_styli = {0: "-", 1: "--", 2: ":", 3: "-."}
        self.serie[row]["styl_linii"] = mapa_styli.get(self.cmb_line_style.currentIndex(), "-")
        self.serie[row]["grubosc"] = self.spn_line_width.value()
        self._odswiez_wiersze_serii(row)
        self.odswiez_wykres()

    def zmien_kolor(self):
        row = self._indeks_wiersza(self.drzewo_krzywych.currentItem())
        if row < 0 or row >= len(self.serie):
            return
        kolor = QColorDialog.getColor(QColor(self.serie[row]["kolor"]), self, "Wybierz kolor krzywej i tła")
        if kolor.isValid():
            self.serie[row]["kolor"] = kolor.name()
            self._odswiez_wiersze_serii(row)
            self.odswiez_wykres()

    def _jednostka_y(self):
        """The unit of the plotted Y (of the first curve): 'A/cm²', 'A', … or ''."""
        kolumna = next((s.get("kol_y") for s in self.serie if s.get("kol_y")), "")
        return split_unit(quantity(kolumna))[1] if kolumna else ""

    def mnoznik_y(self) -> float:
        """The factor of the Y values: 1 or 1000 (the switch "Jednostka Y", formerly "Skala osi Y" 1× / 1000×)."""
        return 1000.0 if self.grp_y_mult.checkedId() == 1 else 1.0

    def ustaw_mnoznik_y(self, idx):
        """0: as measured (1×), 1: ×1000 (A → mA)."""
        self.grp_y_mult.button(idx).setChecked(True)

    def zmieniono_mnoznik_y(self, idx):
        obecny_y = self.inp_ylabel.text()
        if idx == 1 and "[A/" in obecny_y:
            self.inp_ylabel.setText(obecny_y.replace("[A/", "[mA/"))
        elif idx == 0 and "[mA/" in obecny_y:
            self.inp_ylabel.setText(obecny_y.replace("[mA/", "[A/"))
        elif idx == 1 and "[A]" in obecny_y:          # current in A (no area set)
            self.inp_ylabel.setText(obecny_y.replace("[A]", "[mA]"))
        elif idx == 0 and "[mA]" in obecny_y:
            self.inp_ylabel.setText(obecny_y.replace("[mA]", "[A]"))
        else:
            self.odswiez_wykres()

    # -------------------------------------------------------------------------
    # RYSOWANIE WYKRESU, SKALI OSI ORAZ CIENIOWANEGO TŁA
    # -------------------------------------------------------------------------
    def _pobierz_granice_obszaru(self, s, mnoznik_y):
        typ = self.cmb_obszar_typ.currentIndex()
        if typ == 3 or not s.get("ma_obszar", False):
            return None, None

        y_mean = s["y"] * mnoznik_y
        if typ == 0 and s.get("y_std") is not None:
            err = s["y_std"] * mnoznik_y
            return y_mean - err, y_mean + err
        elif typ == 1 and s.get("y_min") is not None and s.get("y_max") is not None:
            return s["y_min"] * mnoznik_y, s["y_max"] * mnoznik_y
        elif typ == 2 and s.get("y_sem") is not None:
            err = s["y_sem"] * mnoznik_y
            return y_mean - err, y_mean + err
        return None, None

    def _rysuj_zawartosc_na_figurze(self, fig):
        fig.clear()
        fig.patch.set_facecolor("white")
        ax = fig.add_subplot(111)

        from gui.plots.plot_style import apply_grid
        style = self.style_panel.style()

        mnoznik_y = self.mnoznik_y()
        alpha_tla = self.spn_alpha.value()

        widoczne_serie = [s for s in self.serie if s.get("widoczna", True)]
        for s in widoczne_serie:
            y_dol, y_gora = self._pobierz_granice_obszaru(s, mnoznik_y)
            if y_dol is not None and y_gora is not None:
                ax.fill_between(
                    s["x"], y_dol, y_gora,
                    color=s["kolor"],
                    alpha=alpha_tla,
                    linewidth=0
                )

            ax.plot(
                s["x"], s["y"] * mnoznik_y,
                color=s["kolor"],
                linestyle=s["styl_linii"],
                linewidth=s["grubosc"],
                label=s["nazwa"]
            )

        xmin = _parsuj_liczbe(self.inp_xmin.text())
        xmax = _parsuj_liczbe(self.inp_xmax.text())
        xstep = _parsuj_liczbe(self.inp_xstep.text())

        ymin = _parsuj_liczbe(self.inp_ymin.text())
        ymax = _parsuj_liczbe(self.inp_ymax.text())
        ystep = _parsuj_liczbe(self.inp_ystep.text())

        if xmin is not None or xmax is not None:
            ax.set_xlim(left=xmin, right=xmax)
        if ymin is not None or ymax is not None:
            ax.set_ylim(bottom=ymin, top=ymax)

        if xstep is not None and xstep > 0:
            x0, x1 = ax.get_xlim()
            if 0 < abs(x1 - x0) / xstep <= 150:
                if xmin is not None and xmax is not None and xmin < xmax:
                    ax.set_xticks(np.arange(xmin, xmax + xstep * 1e-5, xstep))
                    ax.set_xlim(xmin, xmax)
                else:
                    ax.xaxis.set_major_locator(MultipleLocator(xstep))

        if ystep is not None and ystep > 0:
            y0, y1 = ax.get_ylim()
            if 0 < abs(y1 - y0) / ystep <= 150:
                if ymin is not None and ymax is not None and ymin < ymax:
                    ax.set_yticks(np.arange(ymin, ymax + ystep * 1e-5, ystep))
                    ax.set_ylim(ymin, ymax)
                else:
                    ax.yaxis.set_major_locator(MultipleLocator(ystep))

        if self.inp_title.text().strip():
            ax.set_title(tekst_do_wykresu(self.inp_title.text()), pad=8, **style.title_font())

        ax.set_xlabel(tekst_do_wykresu(self.inp_xlabel.text()), **style.label_font())
        ax.set_ylabel(tekst_do_wykresu(self.inp_ylabel.text()), **style.label_font())

        ax.tick_params(labelsize=style.tick_pt, labelfontfamily=style.family)
        for tick in ax.get_xticklabels() + ax.get_yticklabels():
            tick.set_fontweight(style.tick_weight)
            tick.set_fontstyle("normal")

        apply_grid(ax, style)

        leg_idx = self.cmb_legend_loc.currentIndex() if self.chk_legenda.isChecked() else 5     # 5: none
        if leg_idx < 5 and widoczne_serie:
            mapa_loc = {
                0: "best",
                1: "upper left",
                2: "upper right",
                3: "lower left",
                4: "lower right"
            }
            ax.legend(prop=style.legend_prop(), loc=mapa_loc.get(leg_idx, "best"), frameon=True)

        fig.tight_layout(pad=0.6)
        return ax

    def odswiez_wykres(self):
        if self._blokuj_odswiezanie:
            return

        w_in = self.spn_width_cm.value() / 2.54
        h_in = self.spn_height_cm.value() / 2.54

        base_dpi = getattr(self.fig, "_original_dpi", 100.0)
        target_w = int(round(w_in * base_dpi))
        target_h = int(round(h_in * base_dpi))

        if self.canvas.width() != target_w or self.canvas.height() != target_h:
            self.canvas.setFixedSize(target_w, target_h)

        self.ax = self._rysuj_zawartosc_na_figurze(self.fig)
        self.canvas.draw()
        self.canvas.update()

    # -------------------------------------------------------------------------
    # EKSPORT DO EXCELA / LABPLOT ORAZ ZAPIS OBRAZKA 300 DPI
    # -------------------------------------------------------------------------
    def eksportuj_xy_do_pliku(self):
        widoczne_serie = [s for s in self.serie if s.get("widoczna", True)]
        if not widoczne_serie:
            return
        from gui.plots.save_plot import ask_save_path
        sciezka = ask_save_path(
            self, "Zapisz kolumny X i Y pod LabPlot / Excel",
            "Dane_Wykresu_XY_LabPlot.xlsx",
            "Plik Excel (*.xlsx);;Plik CSV rozdzielany tabulatorem (*.csv)"
        )
        if not sciezka:
            return

        mnoznik_y = self.mnoznik_y()
        max_len = max(len(s["x"]) for s in widoczne_serie)
        kolumny = {}

        if not old_format():
            tabela, naglowki = self._tabela_xy(widoczne_serie, mnoznik_y, max_len)
            if sciezka.lower().endswith(".csv"):
                write_csv(sciezka, tabela, naglowki)
            else:
                with pd.ExcelWriter(sciezka, engine="xlsxwriter") as writer:
                    write_table(writer, tabela, naglowki, "Dane_XY_LabPlot")
            self._komunikat_zapisano_xy(sciezka)
            return

        for idx, s in enumerate(widoczne_serie):
            nazwa = s["nazwa"]
            n = len(s["x"])
            x_pad = np.full(max_len, np.nan)
            y_pad = np.full(max_len, np.nan)
            x_pad[:n] = s["x"]
            y_pad[:n] = s["y"] * mnoznik_y
            kolumny[f"X_{nazwa}"] = x_pad
            kolumny[f"Y_{nazwa}"] = y_pad

            if s.get("ma_obszar", False) and s.get("y_std") is not None:
                sd_pad = np.full(max_len, np.nan)
                sd_pad[:n] = s["y_std"] * mnoznik_y
                kolumny[f"Y_SD_{nazwa}"] = sd_pad

                y_dol, y_gora = self._pobierz_granice_obszaru(s, mnoznik_y)
                if y_dol is not None and y_gora is not None:
                    dol_pad = np.full(max_len, np.nan)
                    gora_pad = np.full(max_len, np.nan)
                    dol_pad[:n] = y_dol
                    gora_pad[:n] = y_gora
                    kolumny[f"Y_Dolny_Obszar_{nazwa}"] = dol_pad
                    kolumny[f"Y_Gorny_Obszar_{nazwa}"] = gora_pad

        df_out = pd.DataFrame(kolumny)
        self._zapisz_tabele_xy(df_out, sciezka)

    def _zapisz_tabele_xy(self, df_out, sciezka):
        if sciezka.lower().endswith(".csv"):
            df_out.to_csv(sciezka, sep="\t", index=False)
        else:
            with pd.ExcelWriter(sciezka, engine="xlsxwriter") as writer:
                df_out.to_excel(writer, sheet_name="Dane_XY_LabPlot", index=False)
        self._komunikat_zapisano_xy(sciezka)

    def _komunikat_zapisano_xy(self, sciezka):
        QMessageBox.information(
            self, "Zapisano dane XY",
            f"Zapisano kolumny X i Y (wraz z granicami obszaru błędu) pod LabPlot:\n{sciezka}"
        )

    # kind of the band (cmb_obszar_typ) → names of its lower and upper edge
    KRAWEDZIE_OBSZARU = {0: ('− SD', '+ SD'), 1: ('min', 'max'), 2: ('− SEM', '+ SEM')}

    def _tabela_xy(self, serie, mnoznik_y, max_len) -> tuple[pd.DataFrame, list]:
        """The visible curves as X and Y columns, and the header of each: (curve, quantity), e.g.
        ("Probka_A – HER_#1_#1", "E vs RHE [V]"), the band of a mean as "J_GEO − SD [A/cm²]" etc."""
        typ = self.cmb_obszar_typ.currentIndex()
        naglowki, dane = [], []

        def dodaj(krzywa, wielkosc, wartosci):
            kolumna = np.full(max_len, np.nan)
            kolumna[:len(wartosci)] = wartosci
            naglowki.append((krzywa, wielkosc))
            dane.append(kolumna)

        for s in serie:
            # a name changed in the list is kept; the default one becomes "Próbka – plik"
            etykieta = s.get("etykieta") if s.get("etykieta") and s["nazwa"] == s.get("nazwa_domyslna") else s["nazwa"]
            wielkosc_x = quantity(s.get("kol_x") or "X")
            wielkosc_y = scaled_quantity(s.get("kol_y") or "Y", mnoznik_y)
            nazwa_y, jednostka_y = split_unit(wielkosc_y)
            z_jednostka = (lambda tekst: f"{tekst} [{jednostka_y}]") if jednostka_y else (lambda tekst: tekst)

            dodaj(etykieta, wielkosc_x, s["x"])
            dodaj(etykieta, wielkosc_y, s["y"] * mnoznik_y)
            if s.get("ma_obszar", False) and s.get("y_std") is not None:
                dodaj(etykieta, z_jednostka(f'SD of {nazwa_y}'), s["y_std"] * mnoznik_y)
                y_dol, y_gora = self._pobierz_granice_obszaru(s, mnoznik_y)
                if y_dol is not None and y_gora is not None and typ in self.KRAWEDZIE_OBSZARU:
                    dolna, gorna = self.KRAWEDZIE_OBSZARU[typ]
                    dodaj(etykieta, z_jednostka(f'{nazwa_y} {dolna}'), y_dol)
                    dodaj(etykieta, z_jednostka(f'{nazwa_y} {gorna}'), y_gora)

        return pd.DataFrame(dict(enumerate(dane))), unique_pairs(naglowki)

    def figura_do_pliku(self, w_in, h_in):
        """A new figure of w_in × h_in inches with the plot drawn anew, for the saved file (1:1)."""
        fig_export = Figure(figsize=(w_in, h_in), dpi=300, facecolor="white")
        self._rysuj_zawartosc_na_figurze(fig_export)
        return fig_export

    def zapisz_obrazek(self):
        """The common "Zapisz wykres…" (the same as the toolbar diskette)."""
        from gui.plots.save_plot import save_figure
        return save_figure(self, self.canvas)