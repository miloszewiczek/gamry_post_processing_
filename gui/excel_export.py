"""
Eksport → "Wszystkie próbki do Excela" (one file per sample) and the right-click "Zapisz do Excela…"
(the selected measurements in one file). One sheet per group of measurements (tag and cycle), with
the headers of gui/export_headers.py: "Próbka – plik – wielkość [jednostka]", or the old ones when that
option is on. Asks where to save and before overwriting; the data are grouped as before by
ExperimentManager.create_multiindexes (core), only the writing of the file is here.
"""
import re
from pathlib import Path

import pandas as pd
from PyQt5.QtWidgets import QFileDialog, QMessageBox

from gui.export_headers import Labels, write_sheet

LISTED = 10          # at most this many file names in a message
EXCEL_FILTER = 'Pliki Excel (*.xlsx)'


def _names(paths, limit=LISTED) -> str:
    names = [Path(p).name for p in paths]
    more = len(names) - limit
    return '\n'.join(names[:limit]) + (f'\n… i {more} innych' if more > 0 else '')


def sheet_name(key: tuple) -> str:
    """The sheet of a group, as before ('_'.join, at most 31 characters), without characters Excel refuses."""
    return re.sub(r'[\[\]:*?/\\]', '_', '_'.join(str(k) for k in key))[:31]


def write_groups(path, groups: dict, labels: Labels = None) -> list[str]:
    """One sheet per group of measurements (a list of tables put side by side). Returns the sheet names."""
    path = Path(path)
    temporary = path.with_name(path.stem + '.tmp' + path.suffix)       # an old file stays whole if writing fails
    sheets = []
    try:
        with pd.ExcelWriter(temporary, engine='openpyxl', mode='w') as writer:
            for key, tables in groups.items():
                name = sheet_name(key)
                write_sheet(writer, pd.concat(tables, axis=1), name, labels)
                sheets.append(name)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return sheets


def sample_file_names(samples) -> dict:
    """{sample: 'name.xlsx'}; two samples with the same folder name get '_2', '_3'…"""
    names, used = {}, set()
    for sample in samples:
        base = Path(str(sample.sample_name)).name or 'Probka'
        name, n = f'{base}.xlsx', 2
        while name.lower() in used:
            name, n = f'{base}_{n}.xlsx', n + 1
        used.add(name.lower())
        names[sample] = name
    return names


def _write_all(panel, jobs: dict, title: str):
    """jobs: {path: (experiments, group_by)}. Writes the files and says what was written."""
    labels = Labels.of(panel.manager)
    written, failed = [], {}
    for path, (experiments, group_by) in jobs.items():
        try:
            groups = panel.manager.create_multiindexes(experiment_collectible=experiments, group_by=group_by)
            if not groups:
                failed[path] = 'brak danych'
                continue
            write_groups(path, groups, labels)
            written.append(path)
        except PermissionError:
            failed[path] = 'plik jest otwarty w innym programie albo folder jest tylko do odczytu'
        except Exception as error:
            failed[path] = str(error) or type(error).__name__
    if failed:
        reasons = '\n'.join(f'{Path(p).name}: {r}' for p, r in list(failed.items())[:LISTED])
        QMessageBox.warning(panel, title, f'Zapisano plików: {len(written)}\n\nNie zapisano ({len(failed)}):\n{reasons}')
    else:
        folders = {str(Path(p).parent) for p in written}
        where = folders.pop() if len(folders) == 1 else 'kilku folderach'
        QMessageBox.information(panel, title, f'Zapisano plików Excel: {len(written)}\nw folderze: {where}\n\n{_names(written)}')
    return written, failed


def save_samples(panel, samples):
    """Every sample to its own file, in a folder chosen now. Asks before overwriting."""
    title = 'Wszystkie próbki do Excela'
    samples = [s for s in samples if s.experiments]
    if not samples:
        QMessageBox.information(panel, title, 'Brak wczytanych próbek do zapisania.')
        return None
    start = Path(str(samples[0].sample_path)).parent
    folder = QFileDialog.getExistingDirectory(panel, 'Folder na pliki Excel próbek', str(start))
    if not folder:
        return None

    paths = {s: Path(folder) / name for s, name in sample_file_names(samples).items()}
    existing = [p for p in paths.values() if p.exists()]
    if existing:
        answer = QMessageBox.question(
            panel, 'Pliki już istnieją',
            f'W wybranym folderze są już pliki ({len(existing)}) o tych nazwach:\n\n{_names(existing)}\n\n'
            'Tak: nadpisz je. Nie: pomiń te próbki. Anuluj: nic nie zapisuj.',
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.No)
        if answer == QMessageBox.Cancel:
            return None
        if answer == QMessageBox.No:
            paths = {s: p for s, p in paths.items() if p not in existing}
    if not paths:
        return [], {}
    return _write_all(panel, {p: (s.experiments, ('tag', 'cycle')) for s, p in paths.items()}, title)


def save_experiments(panel, experiments):
    """The given measurements to one file chosen now (sheets by tag). Asks before overwriting."""
    title = 'Zapisz do Excela'
    experiments = list(experiments)
    if not experiments:
        QMessageBox.information(panel, title, 'Zaznacz pomiary do zapisania.')
        return None
    folders = {Path(str(e.file_path)).parent for e in experiments}
    first = Path(str(experiments[0].file_path)).parent
    suggested = (first / f'{first.name}.xlsx') if len(folders) == 1 else (first.parent / 'Zaznaczone_pomiary.xlsx')
    path, _ = QFileDialog.getSaveFileName(panel, 'Zapisz zaznaczone pomiary do Excela', str(suggested), EXCEL_FILTER)
    if not path:
        return None
    path = Path(path)
    if path.suffix.lower() != '.xlsx':
        path = path.with_name(path.name + '.xlsx')
        # the save window asked about the name without .xlsx, so ask about this one here
        if path.exists() and QMessageBox.question(
                panel, 'Plik już istnieje', f'Plik {path.name} już istnieje. Nadpisać go?',
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return None
    return _write_all(panel, {path: (experiments, 'tag')}, title)


# ---- "Zapisz analizy…" (the list of analyses) ----------------------------------------------------
def unique_sheet_name(name: str, used: set) -> str:
    """A sheet name Excel accepts: without [ ] : * ? / \\, at most 31 characters, not used yet
    (case ignored). A name that already fits stays as it is."""
    clean = re.sub(r'[\[\]:*?/\\]', '_', str(name)).strip("'") or 'Arkusz'
    candidate, n = clean[:31], 2
    while candidate.upper() in used:
        suffix = f'_{n}'
        candidate, n = clean[:31 - len(suffix)] + suffix, n + 1
    used.add(candidate.upper())
    return candidate


def analysis_tables(analyses) -> dict:
    """{sheet name: table} of every analysis: '<analysis>_<part>', as before."""
    tables, used = {}, set()
    for analysis in analyses:
        for part, data in analysis.get_data().items():
            if isinstance(data, pd.Series):
                data = data.to_frame()
            if not isinstance(data, pd.DataFrame):
                continue
            tables[unique_sheet_name(f'{analysis.name}_{part}', used)] = data
    return tables


def save_analyses(parent, analyses, manager=None):
    """Every analysis on the list to one Excel file chosen now. Asks before overwriting."""
    title = 'Zapisz analizy'
    tables = analysis_tables(analyses)
    if not tables:
        QMessageBox.information(parent, title, 'Brak analiz do zapisania.')
        return None
    path, _ = QFileDialog.getSaveFileName(parent, 'Zapisz analizy do Excela', 'Analizy.xlsx', EXCEL_FILTER)
    if not path:
        return None
    path = Path(path)
    if path.suffix.lower() != '.xlsx':
        path = path.with_name(path.name + '.xlsx')
        if path.exists() and QMessageBox.question(
                parent, 'Plik już istnieje', f'Plik {path.name} już istnieje. Nadpisać go?',
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return None

    labels = Labels.of(manager)
    temporary = path.with_name(path.stem + '.tmp' + path.suffix)
    try:
        with pd.ExcelWriter(temporary, engine='openpyxl', mode='w') as writer:
            for name, table in tables.items():
                write_sheet(writer, table, name, labels)
        temporary.replace(path)
    except PermissionError:
        QMessageBox.warning(parent, title, f'Nie zapisano {path.name}: plik jest otwarty w innym programie '
                                           'albo folder jest tylko do odczytu.')
        return None
    except Exception as error:
        QMessageBox.warning(parent, title, f'Nie zapisano {path.name}:\n{error}')
        return None
    finally:
        temporary.unlink(missing_ok=True)
    QMessageBox.information(parent, title, f'Zapisano arkuszy: {len(tables)}\ndo pliku:\n{path}')
    return path
