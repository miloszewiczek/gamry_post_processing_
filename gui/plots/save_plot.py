"""
One "Zapisz wykres…" for every plot of the program (the main plot, the analysis windows,
Mini Origin, the OCP plot of the reference electrodes and the EIS point selection): the format,
the size on the screen or in cm, the resolution and "Przytnij białe marginesy", then the file.
After a save a light-blue bar on the plot says where the file is (no window to click away).
One place also remembers the folder of the last save.

Every save asks where to write; the dialog starts in the folder used last time and proposes a
name with the sample. Writing over an existing file is always confirmed. The data exports keep
their format: they only use ask_save_path for the folder and the overwrite question.

A canvas can adjust the save:
  save_name           proposed file name (a text or a function)
  save_defaults()     {'size_cm': (w, h), 'trim': bool}: what the dialog starts with
  export_figure(w, h) a new figure of w × h inches drawn for the file, instead of resizing
                      the figure on the screen (Mini Origin draws its plot 1:1 this way)
  layout_for_size(w, h) lay out the screen figure for the size of the file (CDL)
"""
import os
import re
from pathlib import Path

from PyQt5.QtCore import QSettings, QTimer
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
                             QFormLayout, QMessageBox, QSpinBox, QVBoxLayout, QLabel)

FOLDER_KEY = 'save/last_folder'
OPTIONS_GROUP = 'save_plot'

FORMATS = {                     # extension: (name in the list, file filter)
    'png': ('PNG – obraz, do Worda i prezentacji', 'Obraz PNG (*.png)'),
    'pdf': ('PDF – wektorowy, do publikacji', 'Dokument PDF (*.pdf)'),
    'svg': ('SVG – wektorowy, do edycji (Inkscape, LabPlot)', 'Grafika SVG (*.svg)'),
    'tif': ('TIFF – obraz, dla niektórych czasopism', 'Obraz TIFF (*.tif *.tiff)'),
    'eps': ('EPS – wektorowy, dla starszych programów', 'Grafika EPS (*.eps)'),
    'jpg': ('JPG – obraz skompresowany', 'Obraz JPG (*.jpg *.jpeg)'),
}
RASTER = {'png', 'tif', 'jpg'}              # the formats with a resolution (DPI)
TYPED_EXTENSIONS = {'tiff': 'tif', 'jpeg': 'jpg'}
SIZE_SCREEN, SIZE_CM = 'Jak na ekranie', 'Własny (cm)'
NOTICE_MS = 8000                            # how long the "Zapisano wykres" bar stays


# ---- folder and file name ----------------------------------------------------------------------
def last_folder() -> str:
    folder = QSettings().value(FOLDER_KEY, '', type=str)
    return folder if folder and os.path.isdir(folder) else str(Path.home())


def remember_folder(path: str):
    QSettings().setValue(FOLDER_KEY, str(Path(path).parent))


def safe_file_name(name: str, limit: int = 80) -> str:
    """A file name without characters the systems refuse (/ \\ : * ? " < > |)."""
    name = re.sub(r'[\\/:*?"<>|\n\r\t]+', '_', str(name)).strip(' ._') or 'wykres'
    return name[:limit]


def suggested_name(prefix: str, *parts) -> str:
    """e.g. suggested_name('CDL', 'Próbka A') -> 'CDL_Próbka A' (no extension)."""
    words = [str(p) for p in (prefix, *parts) if p not in (None, '')]
    return safe_file_name('_'.join(words))


def _extension_of(filter_text: str) -> str:
    match = re.search(r'\*\.(\w+)', filter_text or '')
    return match.group(1) if match else ''


def ask_save_path(parent, title: str, name: str, filters: str) -> str | None:
    """
    Ask where to save: starts in the folder used last time with the proposed name. Adds the
    extension of the chosen type when it was not typed, asks before writing over a file and
    remembers the folder. None when cancelled.
    """
    start = os.path.join(last_folder(), safe_file_name(name))
    path, chosen = QFileDialog.getSaveFileName(parent, title, start, filters)
    if not path:
        return None
    if not Path(path).suffix:
        extension = _extension_of(chosen) or _extension_of(filters)
        if extension:
            path = f'{path}.{extension}'
            # the file dialog asked about the name without the extension; ask about this one
            if os.path.exists(path):
                answer = QMessageBox.question(
                    parent, 'Plik już istnieje',
                    f'Plik {os.path.basename(path)} już istnieje w tym folderze.\nCzy go zastąpić?',
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                if answer != QMessageBox.Yes:
                    return None
    remember_folder(path)
    return path


# ---- the plot ----------------------------------------------------------------------------------
class SavePlotDialog(QDialog):
    """
    Format and size of the saved plot; the format, the resolution and the size are remembered
    for the next time. A window can start the dialog with its own size and "Przytnij białe
    marginesy" (defaults); that size is then not remembered for the other windows.
    """

    def __init__(self, parent=None, figure=None, defaults: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle('Zapisz wykres')
        self.defaults = dict(defaults or {})
        settings = QSettings()
        settings.beginGroup(OPTIONS_GROUP)

        self.format = QComboBox()
        for extension, (text, _filter) in FORMATS.items():
            self.format.addItem(text, extension)
        index = self.format.findData(settings.value('format', 'png', type=str))
        self.format.setCurrentIndex(max(index, 0))

        self.size = QComboBox()
        self.size.addItems([SIZE_SCREEN, SIZE_CM])
        self.size.setCurrentText(settings.value('size', SIZE_SCREEN, type=str))

        from gui.plots.plot_style import PlotStyle
        style = PlotStyle.load()
        self.width_cm = self._cm_box(settings.value('width_cm', getattr(style, 'width_cm', 15.0), type=float))
        self.height_cm = self._cm_box(settings.value('height_cm', getattr(style, 'height_cm', 10.0), type=float))
        self.dpi = QSpinBox()
        self.dpi.setRange(72, 1200)
        self.dpi.setSingleStep(50)
        self.dpi.setSuffix(' DPI')
        self.dpi.setValue(settings.value('dpi', 300, type=int))
        settings.endGroup()

        if self.defaults.get('size_cm'):
            width, height = self.defaults['size_cm']
            self.size.setCurrentText(SIZE_CM)
            self.width_cm.setValue(width)
            self.height_cm.setValue(height)
        self.trim = QCheckBox('Przytnij białe marginesy')
        self.trim.setToolTip('Plik obejmuje tylko wykres z opisami, bez pustego brzegu wokół\n'
                             '(wymiary pliku mogą być wtedy trochę mniejsze niż podane)')
        self.trim.setChecked(bool(self.defaults.get('trim', False)))

        screen = ''
        if figure is not None:
            w, h = figure.get_size_inches() * 2.54
            from PyQt5.QtCore import QLocale            # the same decimal sign as in the fields
            screen = f"Na ekranie: {QLocale().toString(float(w), 'f', 1)} × {QLocale().toString(float(h), 'f', 1)} cm."
        self.screen_note = QLabel(screen)

        form = QFormLayout()
        form.addRow('Format:', self.format)
        form.addRow('Rozmiar:', self.size)
        form.addRow('Szerokość:', self.width_cm)
        form.addRow('Wysokość:', self.height_cm)
        form.addRow('Rozdzielczość:', self.dpi)
        form.addRow('', self.trim)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText('Wybierz plik…')
        buttons.button(QDialogButtonBox.Cancel).setText('Anuluj')
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.screen_note)
        layout.addWidget(buttons)

        self.size.currentTextChanged.connect(self._update_enabled)
        self.format.currentIndexChanged.connect(self._update_enabled)
        self._update_enabled()

    @staticmethod
    def _cm_box(value: float) -> QDoubleSpinBox:
        box = QDoubleSpinBox()
        box.setRange(2.0, 60.0)
        box.setDecimals(1)
        box.setSingleStep(0.5)
        box.setSuffix(' cm')
        box.setValue(value)
        return box

    def _update_enabled(self, *args):
        custom = self.size.currentText() == SIZE_CM
        self.width_cm.setEnabled(custom)
        self.height_cm.setEnabled(custom)
        self.dpi.setEnabled(self.format.currentData() in RASTER)    # vector formats have no DPI

    def options(self) -> dict:
        custom = self.size.currentText() == SIZE_CM
        return {'format': self.format.currentData(),
                'size_cm': (self.width_cm.value(), self.height_cm.value()) if custom else None,
                'dpi': self.dpi.value(),
                'trim': self.trim.isChecked()}

    def accept(self):
        settings = QSettings()
        settings.beginGroup(OPTIONS_GROUP)
        settings.setValue('format', self.format.currentData())
        settings.setValue('dpi', self.dpi.value())
        if not self.defaults.get('size_cm'):        # a window's own size stays with that window
            settings.setValue('size', self.size.currentText())
            settings.setValue('width_cm', self.width_cm.value())
            settings.setValue('height_cm', self.height_cm.value())
        settings.endGroup()
        super().accept()


def write_figure(canvas, path: str, size_cm=None, dpi: int = 300, file_format: str | None = None,
                 trim: bool = False):
    """
    Save the figure of a canvas. With size_cm the file has exactly this size (the margins are
    computed for it); the plot on the screen is put back afterwards. A canvas can lay itself
    out for the new size with layout_for_size(width_px, height_px) (the CDL plots do), or draw
    a new figure for the file with export_figure(width_in, height_in) (Mini Origin does).
    trim: cut the white margins (bbox_inches='tight'); the file is then a bit smaller.
    """
    figure = canvas.figure
    bbox = 'tight' if trim else None
    export = getattr(canvas, 'export_figure', None)
    from gui import theme                  # the file always in the light colours, whatever the theme
    if export is not None:
        width, height = ((size_cm[0] / 2.54, size_cm[1] / 2.54) if size_cm is not None
                         else tuple(figure.get_size_inches()))
        export(width, height).savefig(path, dpi=dpi, format=file_format, bbox_inches=bbox, facecolor='white')
        return
    screen_size = figure.get_size_inches().copy()
    relayout = getattr(canvas, 'layout_for_size', None)
    try:
        with theme.light_plot(figure):
            if size_cm is not None:
                figure.set_size_inches(size_cm[0] / 2.54, size_cm[1] / 2.54, forward=False)
            if relayout is not None:
                width, height = figure.get_size_inches()
                relayout(width, height)
            figure.savefig(path, dpi=dpi, format=file_format, bbox_inches=bbox, facecolor='white')
    finally:
        figure.set_size_inches(*screen_size, forward=False)
        if relayout is not None:
            width, height = figure.get_size_inches()
            relayout(width, height)
        canvas.draw_idle()


def canvas_file_name(canvas) -> str:
    """The name a window proposes for its plot (canvas.save_name: a text or a function)."""
    name = getattr(canvas, 'save_name', None)
    if callable(name):
        try:
            name = name()
        except Exception:
            name = None
    return safe_file_name(name or 'wykres')


def canvas_defaults(canvas) -> dict:
    """What the save dialog starts with for this canvas (canvas.save_defaults, if it has one)."""
    defaults = getattr(canvas, 'save_defaults', None)
    if callable(defaults):
        try:
            defaults = defaults()
        except Exception:
            defaults = None
    return dict(defaults or {})


def show_saved_notice(canvas, path: str):
    """A light-blue bar on top of the plot: "Zapisano wykres: …". It goes away by itself."""
    from gui.analyses.analysis_frame import InfoBar
    notice = getattr(canvas, '_saved_notice', None)
    if notice is None:
        notice = InfoBar('', canvas)
        notice.setObjectName('saved_notice')
        canvas._saved_notice = notice
        notice._timer = QTimer(notice)
        notice._timer.setSingleShot(True)
        notice._timer.timeout.connect(notice.hide)
        notice.mousePressEvent = lambda event: notice.hide()       # a click hides it at once
    notice.setText(f'Zapisano wykres: <b>{os.path.basename(path)}</b><br>w folderze {os.path.dirname(path)}')
    notice.setToolTip(path)
    notice.setFixedWidth(max(120, min(canvas.width() - 16, 560)))
    notice.adjustSize()
    notice.move(8, 8)
    notice.raise_()
    notice.show()
    notice._timer.start(NOTICE_MS)


def save_figure(parent, canvas, name: str | None = None) -> str | None:
    """
    The common "Zapisz wykres…": format and size, then the file; afterwards the light-blue bar
    on the plot says where it is. The path, or None.
    """
    dialog = SavePlotDialog(parent, canvas.figure, canvas_defaults(canvas))
    if dialog.exec() != QDialog.Accepted:
        return None
    options = dialog.options()
    extension = options['format']
    path = ask_save_path(parent, 'Zapisz wykres', f'{name or canvas_file_name(canvas)}.{extension}',
                         FORMATS[extension][1])
    if not path:
        return None
    # the type follows the extension that was typed (e.g. .pdf in the PNG list)
    typed = Path(path).suffix.lower().lstrip('.')
    typed = TYPED_EXTENSIONS.get(typed, typed)
    file_format = typed if typed in FORMATS else extension
    try:
        write_figure(canvas, path, options['size_cm'], options['dpi'], file_format, options['trim'])
    except Exception as error:
        QMessageBox.critical(parent, 'Nie zapisano wykresu', f'Nie udało się zapisać pliku:\n{path}\n\n{error}')
        return None
    show_saved_notice(canvas, path)
    return path
