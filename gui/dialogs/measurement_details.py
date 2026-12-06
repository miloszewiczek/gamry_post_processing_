"""The "Szczegóły pomiaru" tab: parameters of the selected measurements, view only."""
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFormLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

NOT_SET = 'nie ustawiono'
DIFFERENT = '(różne)'


def _number(value, unit='') -> str:
    try:
        text = f'{float(value):g}'
    except (TypeError, ValueError):
        return str(value)
    return f'{text} {unit}'.strip()


def experiment_fields(exp) -> list[tuple[str, str]]:
    """(name, value) rows for one measurement; reads nothing from disk."""
    area = getattr(exp, 'geometrical_area', 1)
    ecsa = getattr(exp, 'ecsa', 1)
    ru = getattr(exp, 'Ru', 0)
    meta = getattr(exp, 'meta_data', None) or {}
    date = ' '.join(str(meta[k]) for k in ('DATE', 'TIME') if meta.get(k))
    curves = len(exp.data_list) if getattr(exp, 'data_list', None) is not None else None
    return [
        ('Plik', str(exp.file_name)),
        ('Folder', Path(str(exp.file_path)).parent.name),
        ('Typ', type(exp).__name__),
        ('ID', str(exp.id)),
        ('Tag', getattr(exp, 'user_tag', '') or '—'),
        ('Data i godzina', date or '—'),
        ('Powierzchnia', _number(area, 'cm²') + ('' if area != 1 else f' ({NOT_SET})')),
        ('Elektroda odn.', _number(getattr(exp, 'reference_potential', 0), 'V')),
        ('Ru', _number(ru, 'Ω') if ru else f'0 ({NOT_SET})'),
        ('ECSA', _number(ecsa, 'cm²') + ('' if ecsa != 1 else f' ({NOT_SET})')),
        ('Liczba krzywych', str(curves) if curves is not None else '—'),
    ]


class MeasurementDetails(QWidget):
    """Shows the parameters of what is selected in the measurement list. Nothing can be edited here."""


    def __init__(self, parent=None):
        super().__init__(parent)
        self.title = QLabel()
        self.title.setWordWrap(True)
        # Three columns of rows: the panel under the plot is wide and low
        self.form_widget = QWidget()
        columns = QHBoxLayout(self.form_widget)
        self.forms = []
        for _ in range(3):
            form = QFormLayout()
            form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
            columns.addLayout(form, 1)
            self.forms.append(form)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.form_widget)
        from PyQt5.QtGui import QKeySequence
        keys = [QKeySequence(k).toString(QKeySequence.SequenceFormat.NativeText)
                for k in ('Ctrl+Shift+P', 'Ctrl+Shift+C')]
        self.hint = QLabel(f'Zmiana: Parametry → Parametry pomiaru… ({keys[0]}) lub Ustaw ECSA… ({keys[1]})')
        self.hint.setWordWrap(True)
        from gui import theme
        theme.style(self.hint, theme.HINT)

        layout = QVBoxLayout(self)
        layout.addWidget(self.title)
        layout.addWidget(scroll)
        layout.addWidget(self.hint)
        self.show_selection('NONE', [])

    def values(self) -> dict:
        """What is shown now, {name: value} (used by tests)."""
        out = {}
        for form in self.forms:
            for row in range(form.rowCount()):
                label = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
                field = form.itemAt(row, QFormLayout.ItemRole.FieldRole)
                if label and field:
                    out[label.widget().text()] = field.widget().text()
        return out

    def _set_rows(self, rows):
        for form in self.forms:
            while form.rowCount():
                form.removeRow(0)
        per_column = -(-len(rows) // len(self.forms))       # rounded up
        for i, (name, value) in enumerate(rows):
            field = QLabel(value)
            field.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            field.setWordWrap(True)
            self.forms[i // per_column].addRow(name, field)

    def show_selection(self, node_type: str, objects: list):
        if node_type == 'SAMPLE' and objects:
            if len(objects) == 1:
                sample = objects[0]
                self.title.setText(f'<b>Próbka: {sample.sample_name}</b>')
                types = sorted({type(e).__name__ for e in sample.experiments})
                rows = [('Folder', str(sample.sample_path)),
                        ('Liczba pomiarów', str(len(sample.experiments))),
                        ('Typy pomiarów', ', '.join(types) or '—'),
                        ('Tag', sample.user_tag or '—')]
            else:
                self.title.setText(f'<b>Zaznaczono próbki: {len(objects)}</b>')
                rows = [(s.sample_name, f'pomiary: {len(s.experiments)}') for s in objects]
            self._set_rows(rows)
        elif node_type == 'EXPERIMENT' and objects:
            if len(objects) == 1:
                self.title.setText(f'<b>{objects[0].file_name}</b>')
                self._set_rows(experiment_fields(objects[0]))
            else:
                # One row per parameter: the common value, or "(różne)"
                self.title.setText(f'<b>Zaznaczono pomiary: {len(objects)}</b>')
                all_fields = [experiment_fields(e) for e in objects]
                rows = []
                for i, (name, _) in enumerate(all_fields[0]):
                    if name in ('Plik', 'ID', 'Data i godzina'):
                        continue
                    values = {fields[i][1] for fields in all_fields}
                    rows.append((name, values.pop() if len(values) == 1 else DIFFERENT))
                self._set_rows(rows)
        else:
            self.title.setText('Zaznacz pomiar lub próbkę na liście, żeby zobaczyć ich parametry.')
            self._set_rows([])
