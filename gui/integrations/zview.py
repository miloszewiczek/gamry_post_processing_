"""
Eksport → "Pliki EIS do ZView (.z60)…": the selected EIS measurements, or when none is selected
the .DTA files of chosen folders, converted to ZView files (core/functions/zview.py).
Asks where to save and before overwriting; says what was written and what was skipped.
"""
from pathlib import Path

from PyQt5.QtWidgets import QFileDialog, QMessageBox

from core.functions.zview import convert_to_zview, z60_name

LISTED = 10          # at most this many file names in a message


def _names(paths, limit=LISTED) -> str:
    names = [Path(p).name for p in paths]
    more = len(names) - limit
    return '\n'.join(names[:limit]) + (f'\n… i {more} innych' if more > 0 else '')


def source_files(panel) -> list[Path]:
    """The selected EIS measurements; with none selected, the .DTA files of folders chosen now."""
    from core.experiments import EIS
    selected = [e for e in panel.get_selected_experiments() if isinstance(e, EIS)]
    if selected:
        return [Path(e.file_path) for e in selected]
    from gui.widgets.gui_functions import CustomMultiFolderDialog
    files, ok = CustomMultiFolderDialog.get_folders(panel, 'Foldery z pomiarami EIS do ZView')
    if not ok:
        return []
    return [Path(f) for f in files if Path(f).suffix.lower() == '.dta']


def export_to_zview(panel):
    files = source_files(panel)
    if not files:
        QMessageBox.information(panel, 'Brak plików EIS',
                                'Zaznacz pomiary EIS na liście albo wybierz foldery z plikami .DTA.')
        return None
    folder = QFileDialog.getExistingDirectory(panel, 'Folder na pliki ZView (.z60)', str(files[0].parent))
    if not folder:
        return None

    existing = [f for f in files if (Path(folder) / z60_name(f)).exists()]
    if existing:
        answer = QMessageBox.question(
            panel, 'Pliki .z60 już istnieją',
            f'W wybranym folderze są już pliki ZView ({len(existing)}) o tych nazwach:\n\n{_names(existing)}\n\n'
            'Tak: nadpisz je. Nie: pomiń te pomiary. Anuluj: nic nie zapisuj.',
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.No)
        if answer == QMessageBox.Cancel:
            return None
        if answer == QMessageBox.No:
            files = [f for f in files if f not in existing]

    written, skipped = convert_to_zview(files, folder)
    text = f'Zapisano plików .z60: {len(written)}\nw folderze: {folder}'
    if skipped:
        reasons = '\n'.join(f'{p.name}: {r}' for p, r in list(skipped.items())[:LISTED])
        more = len(skipped) - LISTED
        text += f'\n\nPominięto ({len(skipped)}):\n{reasons}' + (f'\n… i {more} innych' if more > 0 else '')
    QMessageBox.information(panel, 'Eksport do ZView', text)
    return written, skipped
