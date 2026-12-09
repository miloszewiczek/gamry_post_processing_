from PyQt5.QtWidgets import (
    QVBoxLayout, QPushButton, QWidget, QListWidget, QListWidgetItem, QLabel, QShortcut, QMenu
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from random import sample
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
from .painting import create_line_icon, ColorManager
import numpy as np
import pandas as pd
import matplotlib.dates as mdates
from core.functions.functions import calc_closest_2D
from core.experiments import Experiment
from matplotlib.widgets import SpanSelector
from scipy.stats import linregress
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from gui import theme
from gui.plots.plot_units import (quantity_of, show_in_units, with_prefix, DELTA_I, TAFEL_DERIVATIVE,
                             robust_limits, choose_scale, tick_text)



ColorRole = Qt.UserRole + 1

EMPTY_PLOT_HINT = 'Zaznacz pomiary na liście i kliknij „Dodaj zaznaczone do wykresu”'


class ThemedToolbar(NavigationToolbar):
    """Matplotlib's toolbar with the line icons of the program (gui/theme.py)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from PyQt5.QtCore import QSize
        self.setIconSize(QSize(20, 20))

    def _icon(self, name):
        return theme.plot_toolbar_icon(name) or super()._icon(name)


class PlotToolbar(ThemedToolbar):
    """Matplotlib toolbar with Polish tooltips. "Configure subplots" is left out: the margins
    of the main plot are set automatically, so the curves and axis labels are never cut off."""
    toolitems = [
        ('Home', 'Cały wykres (widok początkowy)', 'home', 'home'),
        ('Back', 'Poprzedni widok', 'back', 'back'),
        ('Forward', 'Następny widok', 'forward', 'forward'),
        (None, None, None, None),
        ('Pan', 'Przesuwanie: lewy przycisk przesuwa, prawy rozciąga\n'
                'Klawisz x lub y: tylko wzdłuż jednej osi', 'move', 'pan'),
        ('Zoom', 'Przybliżanie: zaznacz prostokąt\nKlawisz x lub y: tylko wzdłuż jednej osi',
         'zoom_to_rect', 'zoom'),
        ('Customize', 'Osie i krzywe: zakresy, opisy, kolory, style', 'qt4_editor_options', 'edit_parameters'),
        (None, None, None, None),
        ('Save', 'Zapisz wykres do pliku (PNG, PDF, SVG…)', 'filesave', 'save_figure'),
    ]

    def save_figure(self, *args):
        """The common "Zapisz wykres…" of the program (format, size in cm, remembered folder)."""
        from gui.plots.save_plot import save_figure
        return save_figure(self.canvas.window(), self.canvas)


class AnalysisPlotToolbar(PlotToolbar):
    """The Polish plot toolbar of the analysis windows; they keep the margins button they had."""
    toolitems = PlotToolbar.toolitems[:6] + [
        ('Subplots', 'Marginesy wykresu', 'subplots', 'configure_subplots'),
    ] + PlotToolbar.toolitems[6:]

    def configure_subplots(self, *args):
        # A figure with automatic (constrained) margins ignores manual margins: switch the
        # automatic margins off first, so the "Marginesy wykresu" sliders work as before.
        figure = self.canvas.figure
        engine = figure.get_layout_engine()
        if engine is not None and not engine.adjust_compatible:
            figure.set_layout_engine(None)
        return super().configure_subplots(*args)


def plot_labels(experiments) -> list[str]:
    """
    Names for the legend and the list of curves: the file name without .DTA. When two curves
    have the same file name (the same file name in two sample folders), the folder is added;
    when even that is the same (a duplicated measurement), the ID is added.
    """
    from pathlib import Path
    stems = [Path(str(e.file_path)).stem for e in experiments]
    labels = []
    for exp, stem in zip(experiments, stems):
        label = stem
        if stems.count(stem) > 1:
            label = f'{Path(str(exp.file_path)).parent.name}/{stem}'
        labels.append(label)
    return [f'{label} (ID {exp.id})' if labels.count(label) > 1 else label
            for exp, label in zip(experiments, labels)]



class PlottingCanvas(FigureCanvas):

    data_requested = pyqtSignal(list)
    plotStatus = pyqtSignal(object)      # what plot_experiments left out or warns about

    def __init__(self, toolbar = False, auto_margins = False):
        # auto_margins: matplotlib places the axes so that tick labels, axis titles and the
        # legend always fit, also after resizing the window
        self.fig = Figure(figsize = (5, 4), dpi=100, layout = 'constrained' if auto_margins else None)
        super().__init__(self.fig)
        theme.follow_plot(self)                # dark on the screen in the dark theme (gui/theme.py)
        self.axes = self.fig.add_subplot(111)
        self.selected_point_scatter = None
        self.selected_point_annotate = None
        if toolbar:
            self.setup_toolbar()


    def setup_toolbar(self):
        # the Polish toolbar with the margins button and the common "Zapisz wykres…" (EIS point selection)
        self.toolbar = AnalysisPlotToolbar(self)
    
    def get_toolbar(self):
        if hasattr(self, 'toolbar'):
            return self.toolbar
        else:
            print('No toolbar. Please add one using setup_toolbar.')
            return


    def plot_experiments(self, experiments_list: list[tuple] = None):
        """
        Draw (experiment, colour) or (experiment, colour, label) entries. Each experiment
        gets one legend entry, also when it has several curves (cycles).

        The axis titles come from the columns that are drawn. Curves whose axes differ from
        the first curve (e.g. I next to j_GEO) are not drawn; E and E_iR may share the axis,
        with a warning. What was left out is in self.plot_status and sent by plotStatus.
        """
        from gui.plots.plot_units import quantity_of, choose_scale
        self.axes.clear()
        status = {'skipped': [], 'message': '', 'level': ''}

        if experiments_list:
            labels = [entry[2] if len(entry) > 2 else None for entry in experiments_list]
            if None in labels:
                labels = plot_labels([entry[0] for entry in experiments_list])
            entries = [(exp, color, label, quantity_of(exp.default_x, exp), quantity_of(exp.default_y, exp))
                       for (exp, color, *_), label in zip(experiments_list, labels)]

            # Only curves with the same quantities on both axes as the first one
            _, _, _, ref_x, ref_y = entries[0]
            drawn = []
            for entry in entries:
                exp, _, label, qx, qy = entry
                differences = [f'{q.plain_label()} zamiast {ref.plain_label()}'
                               for q, ref in ((qx, ref_x), (qy, ref_y)) if q.key != ref.key]
                if differences:
                    status['skipped'].append((exp, ', '.join(differences)))
                else:
                    drawn.append(entry)

            data = [exp.get_plot_data() for exp, *_ in drawn]
            all_x = [df.iloc[:, 0].to_numpy() for dfs in data for df in dfs]
            all_y = [df.iloc[:, 1].to_numpy() for dfs in data for df in dfs]
            fx, unit_x = choose_scale(np.concatenate(all_x) if all_x else [], ref_x)
            fy, unit_y = choose_scale(np.concatenate(all_y) if all_y else [], ref_y)

            # E and E_iR on one axis: allowed, the iR-corrected curves are marked in the legend
            mixed_ir = [axis for axis, i in (('x', 3), ('y', 4))
                        if len({entry[i].ir_corrected for entry in drawn}) > 1]

            for (exp, color, label, qx, qy), dfs in zip(drawn, data):
                if mixed_ir and (qx.ir_corrected or qy.ir_corrected):
                    label = f'{label} (korekcja iR)'
                for i, df in enumerate(dfs):
                    self.axes.plot(df.iloc[:, 0] * fx, df.iloc[:, 1] * fy, color=color,
                                   label=label if i == 0 else '_nolegend_')

            def axis_title(q, unit, axis):
                if axis in mixed_ir:
                    reference = q.key.split(' vs ')[-1]
                    return f'E, E$_{{iR}}$ vs {reference} [{unit}]'
                return q.label(unit)

            self.axes.set_xlabel(axis_title(ref_x, unit_x, 'x'))
            self.axes.set_ylabel(axis_title(ref_y, unit_y, 'y'))
            # Plain numbers on the axes: the unit is in the title, never a "1e-6" above the axis
            self.axes.ticklabel_format(useOffset=False, style='plain')
            self.axes.grid(True, alpha=0.3)
            if self.axes.lines:
                legend = self.axes.legend(fontsize='small', framealpha=0.85)
                legend.set_draggable(True)      # the legend can be moved with the mouse

            messages = []
            if status['skipped']:
                messages.append(
                    f'Nie narysowano krzywych: {len(status["skipped"])}. Mają inne osie niż pierwsza krzywa '
                    f'({status["skipped"][0][1]}). Ustaw parametry (Parametry → Parametry pomiaru…) '
                    f'albo usuń je z wykresu.')
            if mixed_ir:
                messages.append('Na wykresie są krzywe z korekcją iR i bez niej; '
                                'krzywe z korekcją mają w legendzie dopisek „korekcja iR”.')
            status['message'] = '\n'.join(messages)
            status['level'] = 'block' if status['skipped'] else ('warning' if mixed_ir else '')
        else:
            self.axes.text(0.5, 0.5, EMPTY_PLOT_HINT, ha='center', va='center', wrap=True,
                           color='gray', transform=self.axes.transAxes)
            self.axes.set_xticks([])
            self.axes.set_yticks([])

        self.plot_status = status
        self.plotStatus.emit(status)
        self.draw_idle()

    def plot_experiments_no_color(self, experiments_list: list[Experiment] = None, curves = None, **kwargs):
        self.axes.clear()
        self.selected_point_scatter = None
        self.selected_point_annotate = None

        if experiments_list:
            if not isinstance(experiments_list, list):
                experiments_list = [experiments_list]

            for exp in experiments_list:
                # Wywołujemy nową, mądrzejszą metodę z klasy Experiment
                exp.plot(ax=self.axes, curves = curves, **kwargs)
            
            # Dodatki estetyczne, o których Experiment nie musi wiedzieć
            self.axes.set_xlabel(experiments_list[0].default_x_plot)
            self.axes.set_ylabel(experiments_list[0].default_y_plot)
            self.axes.grid(True, alpha=0.3)
            # self.axes.legend() # Opcjonalnie

        self.draw_idle()

        self.mpl_connect('button_release_event', self.onclick)

    def clear(self):
        self.axes.clear()

    def remove_lines(self):
        current_lines = self.axes.lines
        legend = self.axes.get_legend()
        if legend:
            legend.remove()
        while current_lines:
            current_lines[0].remove()

    def onclick(self, event):
        if (self.selected_point_scatter is not None) and (self.selected_point_annotate is not None):
            self.selected_point_scatter.remove()
            self.selected_point_annotate.remove()

        if event.inaxes:
            x, y  = self.axes.lines[0].get_data()
            self.selected_x, self.selected_y = calc_closest_2D(x, y, event.xdata, event.ydata, self.axes)
            self.selected_point_scatter = self.axes.scatter([self.selected_x], [self.selected_y], facecolors = 'none', color = 'red')
            self.selected_point_annotate = self.axes.annotate(f'{self.selected_x}', (self.selected_x, self.selected_y))
            self.draw_idle()

    def get_selected_point(self):
        return (self.selected_x, self.selected_y)

class OCPPlot(FigureCanvas):
    def __init__(self, figsize = (3,4), dpi = 100, label = None):
        self.fig = Figure(figsize = figsize, dpi = dpi)
        super().__init__(self.fig)
        theme.follow_plot(self)                # dark on the screen in the dark theme (gui/theme.py)

        self.toolbar = ThemedToolbar(self)
        self.save_name = 'OCP'                            # proposed by "Zapisz wykres…"
        # Axes settings
        self.label = label
        self.axes = self.fig.add_subplot(111)
        self.axes.set_title('Open Circuit Potential')
        self.axes.set_xlabel('Time [s]')
        self.axes.set_ylabel('OCP [V]')

        #crosshair
        self.v_line = self.axes.axvline(color = 'gray', linestyle="--", linewidth = 0.8, visible = False)
        self.h_line = self.axes.axhline(color = 'gray', linestyle="--", linewidth = 0.8, visible = False)


    
    def activate(self, event, button, callback = None):
        
        #connecting functions
        self.button_to_release = button
        self.callback = callback

        self.cids = [self.fig.canvas.mpl_connect('button_release_event', self.on_release),
                    self.fig.canvas.mpl_connect('motion_notify_event', self.on_movement)]
        
    
    def deactivate(self, event):
        for cid in self.cids:
            self.fig.canvas.mpl_disconnect(cid)
        del self.cids

    def on_movement(self, event):
        if not event.inaxes:
            self.v_line.set_visible(False)
            self.h_line.set_visible(False)
        else:
            self.v_line.set_visible(True)
            self.h_line.set_visible(True)
            self.v_line.set_xdata([event.xdata])
            self.h_line.set_ydata([event.ydata])
            self.draw_idle()

    def on_release(self, event):
        """A graph function that allows the user to pick a point on the OCP graph
        and visualize it on the top of the graph. The (x,y) coordinates are stored in picked_x and picked_y attributes."""

        # in case the user already pressed once, delete previous point
        if hasattr(self, 'selected_point'):
            self.selected_point.remove()

        #capturing the data coordinates which need to be normalized later on
        click_x = event.xdata
        click_y = event.ydata

        #grabbing full OCP data
        x_data = self.current_plot.get_xdata()
        y_data = self.current_plot.get_ydata()
        
        # the calc_closest_2D normalizees the x_data and y_data, so that it aligns with the place user pressed
        self.picked_x, self.picked_y = calc_closest_2D(x_data, y_data, click_x, click_y, self.axes)

        # plot is better than scatter, but needs the marker to do one point
        self.selected_point, = self.axes.plot(self.picked_x, self.picked_y, color = 'red', marker = 'o' , markersize = 5)

        #storing the result also in the label
        self.label.setText(f'Current point: {self.picked_x}, {self.picked_y}')
        self.draw_idle()

        self.button_to_release.setEnabled(True)
        self.callback()
        self.deactivate(event)
        
    def contextMenuEvent(self, event):
        menu = QMenu(self)

        action_save_graph = menu.addAction("Zapisz wykres…")
        action_copy_graph = menu.addAction("Kopiuj dane liczbowe")
        action_add_entry = menu.addAction("Dodaj wpis")

        action = menu.exec_(event.globalPos())

        if action == action_save_graph:
            from gui.plots.save_plot import save_figure          # the common "Zapisz wykres…"
            save_figure(self.window(), self)

    def get_entry(self):
        if hasattr(self, 'selected_point'):
            return (self.picked_x, self.picked_y)
        else:
            return

    def plot_experiments(self, experiments_list: list[Experiment] = None):
        if hasattr(self, 'current_plot'):
            self.current_plot.remove()

        for exp in experiments_list:
            if not hasattr(exp, 'data_list'):
                data = exp.load_curves()

            x, y = exp.get_default_columns('both')
            if not hasattr(exp, 'processed_data'):
                processed_data = exp.process_data()
            else:
                processed_data = getattr(exp, 'processed_data')
            self.current_plot, = self.axes.plot(
            processed_data[0][x], 
            processed_data[0][y], 
            picker=5        # 10 pikseli tolerancji (liczba, nie True!)
            )
        
        self.axes.relim()
        self.draw()


    def plot(self, x, y):
        self.axes.plot(x, y)
        self.draw()

    def plot_df(self, df):
        self.axes.clear()
        df.index = pd.to_datetime(df.index)
        df = df.sort_index()
        df.plot(ax = self.axes)
        self.axes.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d %H:%M'))
        self.fig.autofmt_xdate() # Obraca daty
        self.axes.grid(True)
        self.axes.set_title("Pomiary elektrod")
        self.draw() # Odświeżamy Canvas


class MyListWidget(QListWidget):
    def __init__(self):
        super().__init__()
        self.counter = 0


    def addItem(self, item):
        super().addItem(item)

class PlotManagerPanel(QWidget):
    plotsUpdated = pyqtSignal(list)

    def __init__(self, parent = None,):
        super().__init__(parent)

        self.color_manager = ColorManager()
        self.my_layout = QVBoxLayout(self)
        self.list_widget = MyListWidget()

        self.list_widget.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.list_widget.setToolTip('Odznacz, żeby ukryć krzywą; ⌫ usuwa zaznaczone z wykresu')
        self.my_layout.addWidget(self.list_widget)
        btn = QPushButton("Usuń z wykresu")
        btn.setToolTip("Usuń zaznaczone krzywe z wykresu (pomiary zostają na liście)")

        btn.clicked.connect(self.delete_plot)
        btn = self.my_layout.addWidget(btn)

        self.list_widget.itemChanged.connect(self.update_canvas)

        # Delete (and ⌫ on macOS) removes the selected curves from the plot
        from gui.widgets.gui_functions import delete_shortcuts
        self.delete_shortcuts = []
        for key in delete_shortcuts():
            shortcut = QShortcut(key, self.list_widget)
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(self.delete_plot)
            self.delete_shortcuts.append(shortcut)
        

    def add_plots(self, experiments):
        """
        Przyjmuje pojedynczy obiekt eksperymentu lub listę eksperymentów.
        """
        # Jeśli przekazano pojedynczy obiekt, zamień go w listę jednoelementową
        if not isinstance(experiments, list):
            experiments = [experiments]
        
        changed = False
        for exp in experiments:
            # Sprawdzenie duplikatów (Twoja świetna optymalizacja)
            already_exists = False
            for i in range(self.list_widget.count()):
                if self.list_widget.item(i).data(Qt.UserRole) == exp:
                    already_exists = True
                    break
            
            if not already_exists:

                item = QListWidgetItem(str(exp.file_name))
                item.setData(Qt.UserRole, exp)
                item.setToolTip(str(exp.file_path))

                # A colour that no other curve on the plot has
                color = self.color_manager.get_free_color(self.used_colors())
                self.list_widget.blockSignals(True)       # the first redraw is done below
                item.setCheckState(Qt.CheckState.Checked)
                item.setIcon(create_line_icon(color))
                item.setData(ColorRole, color)

                self.list_widget.addItem(item)
                self.list_widget.blockSignals(False)
                changed = True
                
        # Odświeżamy wykres tylko jeśli faktycznie coś dodano
        if changed:
            self.update_canvas()

    def items(self) -> list[QListWidgetItem]:
        return [self.list_widget.item(i) for i in range(self.list_widget.count())]

    def used_colors(self) -> list[str]:
        return [item.data(ColorRole) for item in self.items()]

    def mark_skipped(self, status: dict):
        """Grey out the curves the plot could not draw, with the reason in the tooltip."""
        skipped = {id(exp): reason for exp, reason in status.get('skipped', [])}
        self.list_widget.blockSignals(True)
        for item in self.items():
            exp = item.data(Qt.UserRole)
            if id(exp) in skipped:
                item.setForeground(QColor('gray'))
                item.setToolTip(f'Nie narysowano: {skipped[id(exp)]}\n{exp.file_path}')
            else:
                item.setData(Qt.ItemDataRole.ForegroundRole, None)
                item.setToolTip(str(exp.file_path))
        self.list_widget.blockSignals(False)

    def _refresh_labels(self):
        """Names on the list = names in the legend (folder or ID added only where needed)."""
        items = self.items()
        labels = plot_labels([item.data(Qt.UserRole) for item in items])
        self.list_widget.blockSignals(True)
        for item, label in zip(items, labels):
            item.setText(label)
        self.list_widget.blockSignals(False)
        return labels
    
    def delete_plot(self):
            selected_items = self.list_widget.selectedItems()
            if not selected_items:
                return
                
            for item in selected_items:
                self.list_widget.takeItem(self.list_widget.row(item))
            
            # Po usunięciu zbieramy to, co zostało na liście i odświeżamy wykres
            self.update_canvas()

    def update_canvas(self):
        remaining_experiments = []
        labels = self._refresh_labels()
        for item, label in zip(self.items(), labels):
            if item.checkState() == Qt.CheckState.Checked:
                remaining_experiments.append((item.data(Qt.UserRole), item.data(ColorRole), label))
        
        self.plotsUpdated.emit(remaining_experiments)


class PlottingArea(QWidget):
    def __init__(self):
        super().__init__()

        self.Canvas = PlottingCanvas(auto_margins = True)
        self.Canvas.save_name = 'Wykres'                  # proposed by "Zapisz wykres…"
        self.Canvas.setMinimumSize(300, 200)
        self.axes = self.Canvas.axes
        self.toolbar = PlotToolbar(self.Canvas, self)
        my_layout = QVBoxLayout()
        my_layout.setContentsMargins(0, 0, 0, 0)
        self.btn = QPushButton('Dodaj zaznaczone do wykresu')
        self.btn.setToolTip('Dodaj zaznaczone pomiary do wykresu')
        theme.style(self.btn, theme.PRIMARY_BUTTON)       # the main action, in the accent colour

        # Yellow bar above the plot: curves left out (other axes) or E and E_iR mixed
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        theme.style(self.notice, theme.WARNING_BAR)
        self.notice.hide()
        self.Canvas.plotStatus.connect(self.show_status)

        my_layout.addWidget(self.toolbar)
        my_layout.addWidget(self.notice)
        my_layout.addWidget(self.Canvas)
        my_layout.addWidget(self.btn)

        self.setLayout(my_layout)
        self.Canvas.plot_experiments([])          # empty plot with a hint what to do

    def show_status(self, status: dict):
        self.notice.setText(status.get('message', ''))
        self.notice.setVisible(bool(status.get('message')))

    

class DoubleLayerCanvas(FigureCanvas):
    """
    Two plots of the CDL window: the CV curves (left or top) and the linear fit of the current
    difference vs scan rate (right or bottom).

    The layout does not depend on what is drawn: both plots keep the same proportions, the
    margins are computed once for the labels (constrained layout), and the fit result is a box
    in the upper-left corner of the fit plot (not a legend, which used to squeeze the plots).
    When the canvas is narrow the plots are placed one above the other.
    """
    data_requested = pyqtSignal(list)

    BOX_ASPECT = 0.75           # height / width of each plot
    STACK_BELOW = 1.25          # canvas width / height under which the plots are stacked
    MAX_BOX_LINES = 3           # more fit results than this: only in the table under the plots
    SHORT_NAME = 14             # characters of a sample name shown in the box

    def __init__(self):
        self.fig = Figure(figsize=(10, 4.5), dpi=100, layout='constrained')
        super().__init__(self.fig)
        theme.follow_plot(self)                # dark on the screen in the dark theme (gui/theme.py)

        self.toolbar = AnalysisPlotToolbar(self)

        self.ax_cv, self.ax_cdl = self.fig.subplots(1, 2)
        self.stacked = False
        self.fit_results = []               # [{'label', 'color', 'slope', 'cdl', 'r2'}]
        self.results_box = None
        self.results_font = {}
        self.cv_quantity = None
        self.clear_all()

    # ---- layout ------------------------------------------------------------------------
    def _prepare_axes(self):
        for ax in (self.ax_cv, self.ax_cdl):
            ax.set_box_aspect(self.BOX_ASPECT)
            ax.grid(True, alpha=0.3)
        self.ax_cv.set_title("Woltamperometria cykliczna (CV)")
        self.ax_cdl.set_title("Dopasowanie liniowe $C_{dl}$")
        self.ax_cdl.set_xlabel("Szybkość skanowania [V/s]")
        self.ax_cdl.set_ylabel(DELTA_I.label())

    def arrange(self, stacked: bool):
        """Side by side, or one above the other."""
        if stacked == self.stacked:
            return
        self.stacked = stacked
        grid = self.fig.add_gridspec(2, 1) if stacked else self.fig.add_gridspec(1, 2)
        self.ax_cv.set_subplotspec(grid[0])
        self.ax_cdl.set_subplotspec(grid[1])

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width, height = self.width(), self.height()
        if width > 0 and height > 0:
            self.layout_for_size(width, height)
            self.draw_idle()

    def layout_for_size(self, width, height):
        """Arrangement and result box for a size (the screen, or a saved file of another size)."""
        self.arrange(width < self.STACK_BELOW * height)
        self.update_results_box()

    # ---- CV curves -----------------------------------------------------------------------
    def clear_all(self):
        """Resetuje oba wykresy i nakłada domyślne siatki."""
        self.ax_cv.clear()
        self.ax_cdl.clear()
        self.results_box = None
        self.fit_results = []
        self.cv_quantity = None
        self._prepare_axes()
        self.v_line = self.ax_cv.axvline(color='gray', linestyle="--", linewidth=0.8, visible=True)
        self.draw_idle()

    def clear_except_line(self):
        for line in self.ax_cv.lines[:]:  # [:] tworzy bezpieczną kopię listy do iteracji
            if line is not self.v_line:
                line.remove()  # Usuwa linię fizycznie z wykresu

    def plot_cv_curves(self, experiments_dict: dict[Experiment, list[pd.DataFrame]], **kwargs):
        """Rysuje TYLKO lewy wykres z woltamperometrią."""
        if not experiments_dict:
            return
        first_exp = list(experiments_dict.keys())[0]
        for experiment, data in experiments_dict.items():
            for df in data:
                self.ax_cv.plot(df.iloc[:, 0], df.iloc[:, 1], label=experiment.file_name, **kwargs)
                # the axis titles come from the columns that are really drawn
                self.cv_quantity = (quantity_of(df.columns[0], experiment), quantity_of(df.columns[1], experiment))

        self.move_vline(first_exp.get_half_potential())
        self.ax_cv.relim()
        self.ax_cv.autoscale_view()
        self.update_units()
        self.draw_idle()

    # ---- CDL fit ---------------------------------------------------------------------------
    def clear_fit(self):
        """Empty fit plot, with the same axes, titles and proportions."""
        self.ax_cdl.clear()
        self.results_box = None
        self.fit_results = []
        self._prepare_axes()
        self.draw_idle()

    def plot_cdl_fit(self, sample: str, data, clear=False, **kwargs):
        """Rysuje TYLKO prawy wykres na podstawie wyników z funkcji obliczeniowej."""
        if clear == True:
            self.clear_fit()

        if isinstance(data, pd.DataFrame):
            if data.empty:
                self.draw_idle()
                return
            data = [data]
        elif not data:
            self.draw_idle()
            return

        df = data['df_data']
        fitting_data_df = data['df_fitting']
        slope = fitting_data_df['Slope'].iloc[0]
        r_square = fitting_data_df['R^2'].iloc[0]
        cdl = fitting_data_df['Cdl [F]'].iloc[0] if 'Cdl [F]' in fitting_data_df else slope / 2

        # 1. Punkty pomiarowe (Scanrate vs Difference), 2. dopasowana prosta
        self.ax_cdl.plot(df['Scanrate [V/s]'], df['Difference [A]'], 'o', **kwargs)
        self.ax_cdl.plot(df['Scanrate [V/s]'], df['Line fit [A]'], '--', label=sample or None, **kwargs)

        self.fit_results.append({'label': sample, 'color': kwargs.get('color'),
                                 'slope': slope, 'cdl': cdl, 'r2': r_square})
        self.update_units()
        self.update_results_box()
        self.draw_idle()

    # ---- units and the result box ----------------------------------------------------------
    def update_units(self):
        """Axis numbers in A, mA, µA … (only the drawing; the data stay in A)."""
        if self.cv_quantity is not None:
            x_quantity, y_quantity = self.cv_quantity
            curves = [line for line in self.ax_cv.lines if line is not self.v_line]
            y_values = np.concatenate([np.asarray(l.get_ydata(), float) for l in curves]) if curves else []
            show_in_units(self.ax_cv, y_quantity, y_values, axis='y')
            show_in_units(self.ax_cv, x_quantity, [], axis='x')
        fit_values = [np.asarray(l.get_ydata(), float) for l in self.ax_cdl.lines]
        show_in_units(self.ax_cdl, DELTA_I, np.concatenate(fit_values) if fit_values else [], axis='y')

    def set_results_font(self, font: dict):
        """Font of the result box (the legend font of the common "Czcionki i wygląd" settings)."""
        self.results_font = dict(font)
        self.update_results_box()

    def _short(self, label: str) -> str:
        return label if len(label) <= self.SHORT_NAME else label[:self.SHORT_NAME - 1] + '…'

    def _box_variants(self) -> list[str]:
        """Texts for the box, from the most detailed to the shortest."""
        results = self.fit_results
        if len(results) == 1:
            r = results[0]
            lines = [f"Nachylenie = {with_prefix(r['slope'], 'A·s/V')}",
                     f"C$_{{dl}}$ = {with_prefix(r['cdl'], 'F')}",
                     f"r$^2$ = {r['r2']:.4f}"]
            if r['label']:
                lines.insert(0, self._short(r['label']))
            return ['\n'.join(lines), '\n'.join(lines[-3:])]
        table_note = 'Wyniki: tabela pod wykresami'
        if len(results) <= self.MAX_BOX_LINES:
            full = '\n'.join(f"{self._short(r['label'])}: C$_{{dl}}$ = {with_prefix(r['cdl'], 'F')}, "
                             f"r$^2$ = {r['r2']:.4f}" for r in results)
            short = '\n'.join(f"{self._short(r['label'])}: C$_{{dl}}$ = {with_prefix(r['cdl'], 'F')}" for r in results)
            return [full, short, table_note]
        return [table_note]

    def update_results_box(self):
        """The fit result in the upper-left corner of the fit plot, always inside the plot."""
        if self.results_box is not None:
            self.results_box.remove()
            self.results_box = None
        if not self.fit_results:
            return
        variants = self._box_variants()
        box = self.ax_cdl.text(0.03, 0.97, variants[0], transform=self.ax_cdl.transAxes,
                               ha='left', va='top', clip_on=True, zorder=5,
                               bbox=dict(boxstyle='round,pad=0.35', facecolor='white',
                                         edgecolor='0.7', alpha=0.9),
                               **self.results_font)
        box.set_in_layout(False)            # the box never moves the plots
        self.results_box = box
        # take the first text that fits inside the plot at its current size
        try:
            self.fig.draw_without_rendering()
            renderer = self.get_renderer()
            inside = self.ax_cdl.get_window_extent(renderer)
            pad = 0.35 * box.get_fontsize() * self.fig.dpi / 72 + 2      # the frame around the text
            for text in variants:
                box.set_text(text)
                extent = box.get_window_extent(renderer)
                if extent.x1 + pad <= inside.x1 and extent.y0 - pad >= inside.y0:
                    break
        except Exception:
            pass

    def move_vline(self, position):

        if self.v_line is None:
            return
        
        try:
            self.v_line.set_xdata([position, position])
            self.draw_idle()
        except:
            return


class TafelCanvas(FigureCanvas):
    data_requested = pyqtSignal(list)
    range_selected = pyqtSignal(float, float)

    def __init__(self):
        # constrained layout: the axis titles always fit, without tight_layout calls
        self.fig = Figure(figsize=(10, 6), dpi=100, layout='constrained')
        super().__init__(self.fig)
        theme.follow_plot(self)                # dark on the screen in the dark theme (gui/theme.py)
        
        # Tworzymy pierwszy wykres (górny)
        self.tafel_cv = self.fig.add_subplot(2, 1, 1)
        self.regression_line = None
        self.toolbar = AnalysisPlotToolbar(self)

        # Tworzymy drugi wykres (dolny) i łączymy oś X z górnym
        self.tafel_derivative = self.fig.add_subplot(2, 1, 2, sharex=self.tafel_cv)
        self.bottom_highlight = None
        # Opcjonalnie: ukrywa powtarzające się etykiety osi X na górnym wykresie
        # dzięki czemu wykresy ładniej do siebie przylegają
        self.tafel_cv.tick_params(labelbottom=False)
        # Będzie działał na osi X wykresu tafel_cv
        self.current_range = None  # Tu będziemy trzymać krotkę (xmin, xmax)
        self.span_selector = SpanSelector(
            ax=self.tafel_cv,
            onselect=self._on_span_select,
            direction="horizontal",
            useblit=True,
            props=dict(alpha=0.3, facecolor="orange"),
            interactive=True
        )
        self.set_axis_titles()

    # the derivative is noisy; its axis shows the middle of the values, never more than ±1 V/dec
    DERIVATIVE_LIMIT = 1.0

    def set_axis_titles(self, experiment=None):
        """Axis titles from the drawn columns: E (vs RHE or vs odn.) over log10|j_GEO|."""
        x_column = getattr(getattr(self, 'current_x', None), 'name', 'log10 J_GEO [A/cm2]')
        y_column = getattr(getattr(self, 'current_y', None), 'name', 'E vs RHE [V]')
        x_quantity = quantity_of(x_column, experiment)
        self.tafel_cv.set_ylabel(quantity_of(y_column, experiment).label())
        self.tafel_derivative.set_xlabel(x_quantity.label())
        self.tafel_derivative.set_ylabel(TAFEL_DERIVATIVE.label())

    def apply_common_style(self):
        """Fonts and grid of the common "Czcionki i wygląd" settings."""
        from gui.plots.plot_style import PlotStyle, apply_style
        apply_style(self.fig, PlotStyle.load())

    def _on_span_select(self, xmin: float, xmax: float):
        # 1. Odświeżamy prostokąt na dolnym wykresie (tak jak ostatnio ustaliliśmy)
        if self.bottom_highlight is not None:
            self.bottom_highlight.remove()
        self.bottom_highlight = self.tafel_derivative.axvspan(xmin, xmax, facecolor="orange", alpha=0.3)
        self.draw_idle()
        
        # 2. ZAPISUJEMY wybrany zakres do pamięci zamiast od razu emitować sygnał analizy
        self.current_range = (xmin, xmax)
        to_tafel_range = (self.current_x >= xmin) & (self.current_x <= xmax)
        self.selected_x = self.current_x[to_tafel_range]
        self.selected_y = self.current_y[to_tafel_range]

        regression = linregress(self.selected_x, self.selected_y)
        self.current_slope = abs(regression.slope)
        self.tafel_cv.set_title(f'Nachylenie Tafela: {round(self.current_slope * 1000, 0)} mV/dec')

        if self.regression_line is not None:
            self.regression_line.remove()
        self.regression_line_data = self.selected_x * regression.slope + regression.intercept
        self.regression_line, = self.tafel_cv.plot(self.selected_x, self.regression_line_data, linewidth = 5, color = 'red')

    def plot_tafel(self, x, y, experiment=None):
        
        self.tafel_cv.set_title('Zaznacz myszą zakres do dopasowania')
        self.current_x = x
        self.current_y = y

        self.tafel_cv.plot(x, y, color = 'blue')
        self.set_axis_titles(experiment)
        self.apply_common_style()
        self.draw_idle()
        return x, y

    def plot_derivative(self, x, dy_dx):
        self.current_dy_dx = dy_dx

        self.tafel_derivative.plot(x, dy_dx, color = 'blue')
        # the range follows the data (it used to be fixed at -1…1 V/dec), spikes are left out
        limits = robust_limits(dy_dx, cap=self.DERIVATIVE_LIMIT)
        self.tafel_derivative.set_ylim(*(limits or (-self.DERIVATIVE_LIMIT, self.DERIVATIVE_LIMIT)))
        self.draw_idle()


    def clear_only_lines(self):
        """Usuwa z obu wykresów tylko narysowane linie (wykresy), pozostawiając tło i prostokąty."""
        # Usuwamy linie z górnego wykresu
        while self.tafel_cv.lines:
            self.tafel_cv.lines[0].remove()
            
        # Usuwamy linie z dolnego wykresu
        while self.tafel_derivative.lines:
            self.tafel_derivative.lines[0].remove()
            
        self.regression_line = None
        # Odświeżamy widok, żeby stare linie zniknęły
        self.draw_idle()

    def get_data(self):
        
        selected_no_indexes = pd.concat((self.selected_x,self.selected_y), axis = 1)
        selected_no_indexes.reset_index(drop = True, inplace = True)
        
        # the fitted line by its two ends (start and end of the selected range), with the
        # column names of the selected data (from the GitHub version)
        line = pd.concat((self.selected_x, self.regression_line_data.rename(self.selected_y.name)), axis=1)
        line = (line.iloc[[0, -1]] if len(line) else line).reset_index(drop=True)

        return {'Slope': self.current_slope,
                'Selected xy': selected_no_indexes,
                'Raw xy': pd.concat((self.current_x, self.current_y), axis =1),
                'Regression line': line}

    @property
    def isSelected(self):
        if self.regression_line:
            return True
        else:
            return False
    

class ChronopointCanvas(FigureCanvas):
    def __init__(self, storage = None):
        # constrained layout: the axis titles always fit (the "T [s]" title used to be cut off)
        self.fig = Figure(figsize=(10, 6), dpi=100, layout='constrained')
        super().__init__(self.fig)
        theme.follow_plot(self)                # dark on the screen in the dark theme (gui/theme.py)
        
        self.ax = self.fig.add_subplot(1,1,1)
        self.ax.set_xlabel(quantity_of('T [s]').label())
        self.ax.set_ylabel(quantity_of('J_GEO [A/cm2]').label())
        self.y_factor, self.y_unit = 1.0, 'A/cm²'

        self.callback = storage
        self.toolbar = AnalysisPlotToolbar(self)

        # (A second super().__init__ call used to be here; it re-created the canvas and
        # left the toolbar pointing to a deleted widget, so the window showed no toolbar.)
        self.selected_point = None
        self.fig.canvas.mpl_connect('button_release_event', self.on_click)
    
    def plot_chrono(self, x, y, experiment=None):

        self.clear_lines(self.ax)

        self.ax.set_title('Kliknij punkt i naciśnij Enter')
        self.ax.plot(x,y, color = 'blue')
        self.ax.relim()
        self.ax.autoscale_view()
        # axis titles from the drawn columns; current density in mA/cm² or µA/cm², no "1e-5"
        # multiplier (only the numbers on the axis are scaled, the data and the click stay in A/cm²)
        x_name, y_name = getattr(x, 'name', 'T [s]'), getattr(y, 'name', 'J_GEO [A/cm2]')
        show_in_units(self.ax, quantity_of(x_name, experiment), [], axis='x')
        self.y_factor, self.y_unit = show_in_units(self.ax, quantity_of(y_name, experiment), y, axis='y')
        from gui.plots.plot_style import PlotStyle, apply_style
        apply_style(self.fig, PlotStyle.load())

        self.current_x = x
        self.current_y = y
        # Forget the point picked on the previous experiment
        self.selected_potential = None
        self.selected_potential_iR = None
        self.draw_idle()

    def on_click(self, event):
        
        if event.inaxes != self.ax:
            return
        if self.selected_point:
            self.selected_point.remove()
        
        x = event.xdata
        y = event.ydata
        self.selected_x, self.selected_y = calc_closest_2D(self.current_x, self.current_y, x, y, self.ax)
        self.selected_point, = self.ax.plot([self.selected_x], [self.selected_y], 'ro', markersize = 8)
        # shown in the unit of the axis; selected_x / selected_y themselves are unchanged
        self.ax.set_title(f'Czas: {tick_text(self.selected_x)} s   Gęstość prądu: '
                          f'{self.selected_y * self.y_factor:.4g} [{self.y_unit}]'.replace('-', '\u2212'))

        # Always computed for the current experiment, so nothing is carried over from the
        # previous one; the iR-corrected value exists only when Ru is set
        self.selected_potential = self.potential
        if self.Ru != 0:
            self.selected_potential_iR = self.potential - self.Ru*self.selected_y*self.geometrical_area
        else:
            self.selected_potential_iR = float('nan')


        if self.callback:
            self.callback()

        self.draw_idle()

    def set_Ru_and_potential_and_area(self, Ru:float, potential: float, geometrical_area:float):
        setattr(self, 'Ru', Ru)
        setattr(self, 'potential', potential)
        setattr(self, 'geometrical_area', geometrical_area)


    def clear_lines(self, ax):
    # Usuwamy linie z dolnego wykresu
        while ax.lines:
            ax.lines[0].remove()
        self.selected_point = None

    @property
    def isSelected(self):
        if self.selected_point:
            return True
        else:
            return False

    def get_data(self):
        """Always (T, E vs RHE, E_iR vs RHE or NaN, J_GEO), so rows of different experiments line up."""
        return self.selected_x, self.selected_potential, self.selected_potential_iR, self.selected_y



# for future
from typing import Dict, Type
canvas_registry: Dict[str, Type[QWidget]] = {
    "tafel", TafelCanvas
}