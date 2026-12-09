"""
Column headers of the Excel files: what each column is, in one of three styles (Eksport menu):

    two rows (default)        Probka_A – HER_#1_#1             (merged over the columns of the measurement)
                              E vs RHE [V] | I [A] | J_GEO [A/cm²]
    one row (e.g. LabPlot)    Probka_A – HER_#1_#1 – E vs RHE [V] | Probka_A – HER_#1_#1 – I [A] | …
    old                       file paths, several header rows, an empty row and the row numbers

The measurement is "sample – file name without .DTA", the tag instead of the sample when it is set.
Only the headers of the written files change: the data in the program, the calculations and the
saved state (pickle) stay as they are. Tables without measurements over the columns (e.g. the
results of an analysis, one measurement per row) have one header row in the two-row style too.
"""
import re
from pathlib import Path

import pandas as pd
from PyQt5.QtCore import QSettings

STYLE_KEY = 'eksport/naglowki'
OLD_FORMAT_KEY = 'eksport/stary_format_naglowkow'      # the former on/off setting of the old style
TWO_ROWS, ONE_ROW, OLD = 'dwa_wiersze', 'jeden_wiersz', 'stary'
STYLES = (TWO_ROWS, ONE_ROW, OLD)
SEPARATOR = ' – '

# levels that say which measurement a column / row belongs to
TAG_LEVELS = ('Tag',)
SAMPLE_LEVELS = ('Sample', 'Sample Name')
FILE_LEVELS = ('Experiment', 'File name', 'Path')
# levels that are only numbers of curves: in the header only when they differ between the columns
COUNTER_LEVELS = ('Cycle', 'Curve', 'Curve number')

# quantities without a unit in the program, and the units in the form of the plots
NAMES = {'Slope': 'Slope [F]', 'Intercept': 'Intercept [A]', 'R^2': 'R² [-]', 'R^2 integral': 'R² integral [-]',
         'N': 'N [-]'}
OVERPOTENTIAL = re.compile(r'^(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)(GEO|ECSA)$')       # '-0.01GEO'
INTERPOLATED = re.compile(r'^(?P<file>.+?\.DTA) \(id (?P<id>\d+)\)$', re.IGNORECASE)   # 'HER_#1_#1.DTA (id 8)'


def header_style() -> str:
    """TWO_ROWS (default), ONE_ROW or OLD."""
    settings = QSettings()
    style = settings.value(STYLE_KEY, '', type=str)
    if style in STYLES:
        return style
    return OLD if settings.value(OLD_FORMAT_KEY, False, type=bool) else TWO_ROWS


def set_header_style(style: str):
    if style not in STYLES:
        raise ValueError(f'unknown header style: {style}')
    QSettings().setValue(STYLE_KEY, style)


def old_format() -> bool:
    """The old headers (file paths, several header rows) instead of the readable ones."""
    return header_style() == OLD


def set_old_format(on: bool):
    """On: the old style. Off: back to the default two rows (when the old style was on)."""
    if on:
        set_header_style(OLD)
    elif old_format():
        set_header_style(TWO_ROWS)


# ---- names ---------------------------------------------------------------------------------------
def file_label(name) -> str:
    """File name without the folder and without .DTA."""
    name = Path(str(name)).name
    return name[:-4] if name.lower().endswith('.dta') else name


def sample_label(sample_name, tag='') -> str:
    """The tag when it is set, else the sample (its folder name)."""
    tag = '' if tag is None or (isinstance(tag, float) and pd.isna(tag)) else str(tag).strip()
    return tag or Path(str(sample_name)).name


def quantity(name) -> str:
    """The name of a quantity with its unit: 'J_GEO [A/cm²]', 'Slope [F]', 'η at J_GEO = -0.01 A/cm² [V]'."""
    name = str(name)
    match = OVERPOTENTIAL.match(name)
    if match:
        return f'η at J_{match.group(2)} = {match.group(1)} A/cm² [V]'
    name = NAMES.get(name, name)
    return name.replace('cm2', 'cm²').replace('R^2', 'R²')


def _level_part(level, value) -> str:
    """A level that is not the measurement: 'Cycle 2', 'E vs RHE = 0.450 V', 'Potential = 0.15 V'."""
    value, level = str(value), str(level)
    unit = re.match(r'^(.*?)\s*\[(.+)\]$', level)
    if unit:
        return f'{unit.group(1)} = {value} {unit.group(2)}'
    return value if value.lower().startswith(level.split()[0].lower()) else f'{level} {value}'


class Labels:
    """Measurement names for the headers; knows the samples (and tags) of the files of the program."""

    def __init__(self, samples=()):
        self.by_path, self.by_id, self.by_file = {}, {}, {}
        for sample in samples:
            for exp in getattr(sample, 'experiments', []):
                label = SEPARATOR.join([sample_label(sample.sample_name, sample.user_tag),
                                        file_label(exp.file_path)])
                self.by_path[str(exp.file_path)] = label
                self.by_id[str(getattr(exp, 'id', ''))] = label
                self.by_file.setdefault(Path(str(exp.file_path)).name, label)

    @classmethod
    def of(cls, manager):
        return cls(manager.samples.values() if manager is not None else ())

    def measurement(self, file_value, sample='', tag='') -> str:
        """Label of a file given by its path or name; the sample/tag of the table when it has one."""
        if sample or tag:
            return SEPARATOR.join([sample_label(sample, tag), file_label(file_value)])
        return self.by_path.get(str(file_value)) or self.by_file.get(Path(str(file_value)).name) \
            or file_label(file_value)

    def column(self, name) -> str:
        """A single-level column: a quantity, or a column of one file (e.g. the interpolated curves)."""
        match = INTERPOLATED.match(str(name))
        if match:
            return self.by_id.get(match.group('id')) or self.measurement(match.group('file'))
        return quantity(name)


# ---- tables --------------------------------------------------------------------------------------
def _parts_of(names: list, values: tuple, labels: Labels, varying: set) -> list[str]:
    """Header parts of one column (levels in the order of the table, quantity last)."""
    by_level = dict(zip(names, values))
    tag = next((by_level[n] for n in TAG_LEVELS if n in by_level), '')
    sample = next((by_level[n] for n in SAMPLE_LEVELS if n in by_level), '')
    file = next((by_level[n] for n in FILE_LEVELS if n in by_level), None)
    parts = []
    if file is not None:
        parts.append(labels.measurement(file, sample, tag))
    elif sample or tag:
        parts.append(sample_label(sample, tag))
    for name, value in zip(names[:-1], values[:-1]):
        if name in TAG_LEVELS + SAMPLE_LEVELS + FILE_LEVELS or str(value) in ('', 'None', 'nan'):
            continue
        if name in COUNTER_LEVELS and name not in varying:
            continue
        parts.append(_level_part(name, value))
    parts.append(labels.column(values[-1]))
    return [p for p in parts if p]


def _unique(headers: list[str]) -> list[str]:
    seen, result = {}, []
    for h in headers:
        seen[h] = seen.get(h, 0) + 1
        result.append(h if seen[h] == 1 else f'{h} ({seen[h]})')
    return result


def joined(pair: tuple[str, str]) -> str:
    """('Probka_A – HER_#1_#1', 'I [A]') → 'Probka_A – HER_#1_#1 – I [A]'."""
    return SEPARATOR.join(p for p in pair if p)


def unique_pairs(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """The same header twice gets ' (2)' after the quantity, as in the one-row style."""
    seen, result = {}, []
    for group, name in pairs:
        seen[(group, name)] = seen.get((group, name), 0) + 1
        result.append((group, name if seen[(group, name)] == 1 else f'{name} ({seen[(group, name)]})'))
    return result


def readable_table(df: pd.DataFrame, labels: Labels = None) -> tuple[pd.DataFrame, list[tuple[str, str]]]:
    """A copy with the row labels as columns (no row numbers), and the header of every column as
    (measurement, quantity [unit]); the measurement is '' for a column that is not of one measurement.
    The values are not changed."""
    labels = labels or Labels()
    out = df.copy()

    # a numbered index (e.g. 'Pt' of the OCP files: 0, 1, 2…) is only the row number
    if out.index.nlevels == 1 and pd.api.types.is_integer_dtype(out.index) \
            and list(out.index) == list(range(len(out))):
        out.index = pd.RangeIndex(len(out))

    front_pairs = []
    if any(name is not None for name in out.index.names):
        # rows: named index levels (Tag, Sample, Cycle, Experiment, Potential…) become columns
        index = out.index.to_frame(index=False)
        names = list(index.columns)
        tag = index[[n for n in names if n in TAG_LEVELS][0]] if any(n in TAG_LEVELS for n in names) else None
        sample = index[[n for n in names if n in SAMPLE_LEVELS][0]] if any(n in SAMPLE_LEVELS for n in names) else None
        file = index[[n for n in names if n in FILE_LEVELS][0]] if any(n in FILE_LEVELS for n in names) else None
        front = []
        if file is not None:
            front_pairs.append(('', 'Measurement'))
            front.append([labels.measurement(f, '' if sample is None else s, '' if tag is None else t)
                          for f, s, t in zip(file, sample if sample is not None else [''] * len(file),
                                             tag if tag is not None else [''] * len(file))])
        elif sample is not None or tag is not None:
            front_pairs.append(('', 'Sample'))
            front.append([sample_label('' if sample is None else s, '' if tag is None else t)
                          for s, t in zip(sample if sample is not None else [''] * len(index),
                                          tag if tag is not None else [''] * len(index))])
        for name in names:
            if name not in TAG_LEVELS + SAMPLE_LEVELS + FILE_LEVELS:
                front_pairs.append(('', quantity(name)))
                front.append(index[name].values)
        front = pd.DataFrame({i: values for i, values in enumerate(front)}, index=range(len(index)))
    else:
        front = pd.DataFrame(index=range(len(out)))

    body = out.reset_index(drop=True)
    pairs = unique_pairs(front_pairs + _header_pairs(body.columns, labels))
    body.columns = range(len(front.columns), len(front.columns) + len(body.columns))
    table = pd.concat([front, body], axis=1)
    table.columns = range(len(pairs))
    return table, pairs


def flat_table(df: pd.DataFrame, labels: Labels = None) -> pd.DataFrame:
    """A copy with one header row of readable names and the row labels as columns (no row numbers).
    The values are not changed."""
    table, pairs = readable_table(df, labels)
    table.columns = [joined(p) for p in pairs]
    return table


def _header_pairs(columns, labels: Labels) -> list[tuple[str, str]]:
    if isinstance(columns, pd.MultiIndex):
        names = [n if n is not None else f'level {i}' for i, n in enumerate(columns.names)]
        varying = {n for i, n in enumerate(names) if columns.get_level_values(i).nunique() > 1}
        pairs = []
        for values in columns:
            parts = _parts_of(names, values, labels, varying)
            pairs.append((SEPARATOR.join(parts[:-1]), parts[-1]) if parts else ('', ''))
        return pairs
    # the curves of one file next to their mean ('Mean J_GEO [A/cm2]'): the file with that quantity
    mean = next((str(c)[5:] for c in columns if str(c).startswith('Mean ')), None)
    return [(labels.column(c), quantity(mean)) if mean and INTERPOLATED.match(str(c))
            else ('', labels.column(c)) for c in columns]


def _headers(columns, labels: Labels) -> list[str]:
    return [joined(p) for p in _header_pairs(columns, labels)]


# ---- writing -------------------------------------------------------------------------------------
def _runs(groups: list[str]):
    """(first, last, group) of every run of the same non-empty group, for the merged cells."""
    start = 0
    for i in range(1, len(groups) + 1):
        if i == len(groups) or groups[i] != groups[start]:
            if groups[start]:
                yield start, i - 1, groups[start]
            start = i


def write_table(writer, table: pd.DataFrame, pairs: list[tuple[str, str]], sheet_name: str, style: str = None):
    """A readable table: in the two-row style the measurement over its columns (merged cells) and the
    quantity under it; in the one-row style (or when no column is of a measurement) one row."""
    style = style or header_style()
    groups = [g for g, _ in pairs]
    if style == ONE_ROW or not any(groups):
        out = table.copy()
        out.columns = _unique([joined(p) for p in pairs]) if style == ONE_ROW else [n for _, n in pairs]
        out.to_excel(writer, sheet_name=sheet_name, index=False)
        return
    table.to_excel(writer, sheet_name=sheet_name, startrow=2, header=False, index=False)
    sheet = writer.sheets[sheet_name]
    names = [n for _, n in pairs]
    if writer.engine == 'xlsxwriter':
        top = writer.book.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'border': 1})
        under = writer.book.add_format({'bold': True, 'border': 1})
        for first, last, group in _runs(groups):
            if first == last:
                sheet.write(0, first, group, top)
            else:
                sheet.merge_range(0, first, 0, last, group, top)
        for col, name in enumerate(names):
            sheet.write(1, col, name, under)
        sheet.freeze_panes(2, 0)
    else:
        from openpyxl.styles import Alignment, Font
        bold, centre = Font(bold=True), Alignment(horizontal='center', vertical='center')
        for first, last, group in _runs(groups):
            cell = sheet.cell(row=1, column=first + 1, value=group)
            cell.font, cell.alignment = bold, centre
            if last > first:
                sheet.merge_cells(start_row=1, start_column=first + 1, end_row=1, end_column=last + 1)
        for col, name in enumerate(names):
            sheet.cell(row=2, column=col + 1, value=name).font = bold
        sheet.freeze_panes = 'A3'


def write_readable(writer, df: pd.DataFrame, sheet_name: str, labels: Labels = None, style: str = None):
    table, pairs = readable_table(df, labels)
    write_table(writer, table, pairs, sheet_name, style)


def write_sheet(writer, df: pd.DataFrame, sheet_name: str, labels: Labels = None):
    """Write one table: readable headers, or the old format when it is chosen."""
    if old_format():
        df.to_excel(writer, sheet_name=sheet_name)
    else:
        write_readable(writer, df, sheet_name, labels)


def write_csv(path, table: pd.DataFrame, pairs: list[tuple[str, str]], style: str = None, sep='\t'):
    """The same in a text file: in the two-row style the measurement is repeated over each of its columns."""
    style = style or header_style()
    out = table.copy()
    if style == ONE_ROW or not any(g for g, _ in pairs):
        out.columns = _unique([joined(p) for p in pairs]) if style == ONE_ROW else [n for _, n in pairs]
    else:
        out.columns = pd.MultiIndex.from_tuples(pairs)
    out.to_csv(path, sep=sep, index=False)


def split_unit(name) -> tuple[str, str]:
    """'J_GEO [A/cm²]' → ('J_GEO', 'A/cm²'); without a unit the second part is ''."""
    match = re.match(r'^(.*?)\s*\[(.+)\]$', str(name))
    return (match.group(1), match.group(2)) if match else (str(name), '')


def scaled_quantity(name, factor: float = 1.0) -> str:
    """The quantity of a column multiplied by factor: ×1000 of A is mA ('J_GEO [mA/cm²]'); another
    unit gets '×1000' in front of it."""
    name = quantity(name)
    if factor == 1:
        return name
    base, unit = split_unit(name)
    if factor == 1000 and unit.startswith('A'):
        return f'{base} [m{unit}]'
    return f'{base} [×{factor:g} {unit}]' if unit else f'{base} [×{factor:g}]'
