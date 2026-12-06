"""
One look for the plots of all analysis windows: fonts (pt), styles, grid and colours.

PlotStyle holds the settings, apply_style() puts them on a figure, and PlotStylePanel is the
"Czcionki i wygląd" box used by the windows. The settings are remembered (QSettings), so every
window opens with the same look. Only the appearance changes, never the data.
"""
from dataclasses import dataclass, asdict, fields

from PyQt5.QtCore import QSettings, pyqtSignal
from PyQt5.QtWidgets import QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QSpinBox

# The same ten colours as the main plot
from gui.plots.painting import PALETTE

FONT_FAMILIES = ('Arial', 'Times New Roman', 'Calibri', 'Helvetica', 'DejaVu Sans')
LABEL_STYLES = ('Normalny', 'Pogrubiony (Bold)', 'Kursywa (Italic)', 'Pogrubiona kursywa')
TICK_STYLES = ('Normalny', 'Pogrubiony (Bold)')
GRID_STYLES = ('Włączona (Przerywana)', 'Włączona (Ciągła)', 'Wyłączona')
SETTINGS_GROUP = 'plot_style'


def available_families() -> list[str]:
    """Fonts of the list that are installed (matplotlib would silently use another one)."""
    from matplotlib import font_manager
    installed = {f.name for f in font_manager.fontManager.ttflist}
    families = [f for f in FONT_FAMILIES if f in installed]
    return families or ['DejaVu Sans']


@dataclass
class PlotStyle:
    family: str = 'Arial'
    label_style: str = LABEL_STYLES[0]      # axis titles and the plot title
    tick_style: str = TICK_STYLES[0]        # numbers on the axes
    label_pt: int = 11
    tick_pt: int = 10
    legend_pt: int = 10
    title_pt: int = 12
    grid: str = GRID_STYLES[0]

    @property
    def weight(self) -> str:
        return 'bold' if 'Pogrub' in self.label_style else 'normal'

    @property
    def fontstyle(self) -> str:
        return 'italic' if 'ursyw' in self.label_style else 'normal'

    @property
    def tick_weight(self) -> str:
        return 'bold' if 'Pogrub' in self.tick_style else 'normal'

    def label_font(self) -> dict:
        return dict(fontname=self.family, fontsize=self.label_pt, fontweight=self.weight, fontstyle=self.fontstyle)

    def title_font(self) -> dict:
        return dict(fontname=self.family, fontsize=self.title_pt, fontweight=self.weight, fontstyle=self.fontstyle)

    def legend_prop(self) -> dict:
        return {'family': self.family, 'size': self.legend_pt, 'weight': 'normal', 'style': 'normal'}

    # ---- remembered between windows and sessions
    @classmethod
    def load(cls) -> 'PlotStyle':
        settings = QSettings()
        settings.beginGroup(SETTINGS_GROUP)
        values = {}
        for f in fields(cls):
            if settings.contains(f.name):
                value = settings.value(f.name)
                try:
                    values[f.name] = f.type(value) if f.type in (int, str) else value
                except (TypeError, ValueError):
                    pass
        settings.endGroup()
        style = cls(**values)
        if style.family not in available_families():
            style.family = available_families()[0]
        return style

    def save(self):
        settings = QSettings()
        settings.beginGroup(SETTINGS_GROUP)
        for key, value in asdict(self).items():
            settings.setValue(key, value)
        settings.endGroup()


def apply_grid(ax, style: PlotStyle):
    if style.grid == GRID_STYLES[0]:
        ax.grid(True, linestyle='--', alpha=0.35)
    elif style.grid == GRID_STYLES[1]:
        ax.grid(True, linestyle='-', alpha=0.25)
    else:
        ax.grid(False)


def apply_style(figure_or_axes, style: PlotStyle, grid: bool = True):
    """
    Put the fonts (and the grid) on every axes of a figure, or on the given axes. The font and
    size of the numbers on the axes are set with tick_params, so they stay after zooming.
    """
    axes = getattr(figure_or_axes, 'axes', None)
    axes = axes if isinstance(axes, list) else [figure_or_axes]
    for ax in axes:
        if ax.get_title():
            ax.set_title(ax.get_title(), **style.title_font())
        ax.set_xlabel(ax.get_xlabel(), **style.label_font())
        ax.set_ylabel(ax.get_ylabel(), **style.label_font())
        ax.tick_params(labelsize=style.tick_pt, labelfontfamily=style.family)
        for tick in ax.get_xticklabels() + ax.get_yticklabels():
            tick.set_fontweight(style.tick_weight)
            tick.set_fontstyle('normal')
        for text in (ax.xaxis.get_offset_text(), ax.yaxis.get_offset_text()):
            text.set_fontsize(style.tick_pt)
            text.set_fontfamily(style.family)
        legend = ax.get_legend()
        if legend is not None:
            for text in legend.get_texts():
                text.set_fontfamily(style.family)
                text.set_fontsize(style.legend_pt)
            if legend.get_title() is not None:
                legend.get_title().set_fontfamily(style.family)
        if grid:
            apply_grid(ax, style)


class PlotStylePanel(QGroupBox):
    """
    The "Czcionki i wygląd" box. Emits changed(PlotStyle) whenever a setting changes and
    remembers the settings for the other windows. with_size adds the size of the figure in cm
    (for the 1:1 figure of Mini Origin).
    """
    changed = pyqtSignal(object)

    def __init__(self, title='Czcionki i wygląd', with_size=False, parent=None):
        super().__init__(title, parent)
        style = PlotStyle.load()
        form = QFormLayout(self)

        self.family = QComboBox()
        self.family.addItems(available_families())
        self.family.setCurrentText(style.family)
        form.addRow('Krój czcionki:', self.family)

        self.label_style = QComboBox()
        self.label_style.addItems(LABEL_STYLES)
        self.label_style.setCurrentText(style.label_style)
        form.addRow('Styl podpisów osi:', self.label_style)

        self.tick_style = QComboBox()
        self.tick_style.addItems(TICK_STYLES)
        self.tick_style.setCurrentText(style.tick_style)
        form.addRow('Styl liczb na osiach:', self.tick_style)

        def points(value, maximum):
            box = QSpinBox()
            box.setRange(6, maximum)
            box.setValue(value)
            box.setSuffix(' pt')
            return box
        self.label_pt = points(style.label_pt, 36)
        self.tick_pt = points(style.tick_pt, 32)
        self.legend_pt = points(style.legend_pt, 32)
        self.title_pt = points(style.title_pt, 36)
        form.addRow('Podpisy osi:', self.label_pt)
        form.addRow('Liczby na osiach:', self.tick_pt)
        form.addRow('Legenda:', self.legend_pt)
        form.addRow('Tytuł:', self.title_pt)

        self.grid = QComboBox()
        self.grid.addItems(GRID_STYLES)
        self.grid.setCurrentText(style.grid)
        form.addRow('Siatka:', self.grid)

        self.width_cm = self.height_cm = None
        if with_size:
            def centimetres(value, low, high):
                box = QDoubleSpinBox()
                box.setRange(low, high)
                box.setSingleStep(0.5)
                box.setValue(value)
                box.setSuffix(' cm')
                return box
            self.width_cm = centimetres(15.0, 5.0, 30.0)
            self.height_cm = centimetres(10.0, 4.0, 25.0)
            form.addRow('Szerokość w Wordzie:', self.width_cm)
            form.addRow('Wysokość w Wordzie:', self.height_cm)

        for combo in (self.family, self.label_style, self.tick_style, self.grid):
            combo.currentTextChanged.connect(self._emit)
        for box in (self.label_pt, self.tick_pt, self.legend_pt, self.title_pt):
            box.valueChanged.connect(self._emit)
        for box in (self.width_cm, self.height_cm):
            if box is not None:
                box.valueChanged.connect(self._emit)

    def style(self) -> PlotStyle:
        return PlotStyle(family=self.family.currentText(), label_style=self.label_style.currentText(),
                         tick_style=self.tick_style.currentText(), label_pt=self.label_pt.value(),
                         tick_pt=self.tick_pt.value(), legend_pt=self.legend_pt.value(),
                         title_pt=self.title_pt.value(), grid=self.grid.currentText())

    def _emit(self, *args):
        style = self.style()
        style.save()
        self.changed.emit(style)
