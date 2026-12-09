"""
Column headers of the Excel files (e.g. for LabPlot): one header row that says what each column is.

    Probka_A – HER_#1_#1 – E vs RHE [V]          (sample – file name without .DTA – quantity [unit])
    NiFe – HER_#1_#3 – J_GEO [A/cm²]             (the tag instead of the sample, when it is set)

Only the headers of the written files change: the data in the program, the calculations and the
saved state (pickle) stay as they are. No empty row under the header and no column with the row
number. The old format (paths, several header rows) can be switched on in Eksport, it is off by
default (OLD_FORMAT_KEY).
"""
import re
from pathlib import Path

import pandas as pd
from PyQt5.QtCore import QSettings

OLD_FORMAT_KEY = 'eksport/stary_format_naglowkow'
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


def old_format() -> bool:
    """The old headers (file paths, several header rows) instead of the readable ones."""
    return QSettings().value(OLD_FORMAT_KEY, False, type=bool)


def set_old_format(on: bool):
    QSettings().setValue(OLD_FORMAT_KEY, bool(on))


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


def flat_table(df: pd.DataFrame, labels: Labels = None) -> pd.DataFrame:
    """A copy with one header row of readable names and the row labels as columns (no row numbers).
    The values are not changed."""
    labels = labels or Labels()
    out = df.copy()

    # a numbered index (e.g. 'Pt' of the OCP files: 0, 1, 2…) is only the row number
    if out.index.nlevels == 1 and pd.api.types.is_integer_dtype(out.index) \
            and list(out.index) == list(range(len(out))):
        out.index = pd.RangeIndex(len(out))

    # rows: named index levels (Tag, Sample, Cycle, Experiment, Potential…) become columns
    if any(name is not None for name in out.index.names):
        index = out.index.to_frame(index=False)
        names = list(index.columns)
        tag = index[[n for n in names if n in TAG_LEVELS][0]] if any(n in TAG_LEVELS for n in names) else None
        sample = index[[n for n in names if n in SAMPLE_LEVELS][0]] if any(n in SAMPLE_LEVELS for n in names) else None
        file = index[[n for n in names if n in FILE_LEVELS][0]] if any(n in FILE_LEVELS for n in names) else None
        front = pd.DataFrame(index=range(len(index)))
        if file is not None:
            front['Measurement'] = [labels.measurement(f, '' if sample is None else s, '' if tag is None else t)
                                    for f, s, t in zip(file, sample if sample is not None else [''] * len(file),
                                                       tag if tag is not None else [''] * len(file))]
        elif sample is not None or tag is not None:
            front['Sample'] = [sample_label('' if sample is None else s, '' if tag is None else t)
                               for s, t in zip(sample if sample is not None else [''] * len(index),
                                               tag if tag is not None else [''] * len(index))]
        for name in names:
            if name not in TAG_LEVELS + SAMPLE_LEVELS + FILE_LEVELS:
                front[quantity(name)] = index[name].values
        body = out.reset_index(drop=True)
        body.columns = _headers(body.columns, labels)
        front.columns = list(front.columns)
        out = pd.concat([front, body], axis=1)
        out.columns = _unique([str(c) for c in out.columns])
        return out

    out = out.reset_index(drop=True)
    out.columns = _unique(_headers(out.columns, labels))
    return out


def _headers(columns, labels: Labels) -> list[str]:
    if isinstance(columns, pd.MultiIndex):
        names = [n if n is not None else f'level {i}' for i, n in enumerate(columns.names)]
        varying = {n for i, n in enumerate(names) if columns.get_level_values(i).nunique() > 1}
        return [SEPARATOR.join(_parts_of(names, values, labels, varying)) for values in columns]
    # the curves of one file next to their mean ('Mean J_GEO [A/cm2]'): the file with that quantity
    mean = next((str(c)[5:] for c in columns if str(c).startswith('Mean ')), None)
    return [SEPARATOR.join([labels.column(c), quantity(mean)]) if mean and INTERPOLATED.match(str(c))
            else labels.column(c) for c in columns]


def write_sheet(writer, df: pd.DataFrame, sheet_name: str, labels: Labels = None):
    """Write one table: readable headers, or the old format when it is switched on."""
    if old_format():
        df.to_excel(writer, sheet_name=sheet_name)
    else:
        flat_table(df, labels).to_excel(writer, sheet_name=sheet_name, index=False)
