"""
Automatic backups of the session, so the work can be restored after a crash or a power cut.

What is saved: the same state as "Plik → Zapisz stan programu…" (samples, measurements with their
parameters, analyses), compressed with gzip, in the folder of the program's data (never in the
project folder), e.g. ~/Library/Application Support/MyChemistryLab/ElectrodeAnalyzer/sesje/.

When: every few minutes when something changed, a moment after an analysis is saved, after
loading files or changing measurement parameters, after an unexpected error and when the
program is closed. Writing is safe: to a temporary file first, then the file is swapped in.
The newest KEEP copies are kept; older ones are deleted.

After a crash: a marker file "the session is running" stays on the disk. At the next start the
program asks "Przywrócić poprzednią sesję?". When the answer is "Nie teraz", the newest copy is
kept aside ("_po_awarii") so the new session cannot push it out.

Not saved: an analysis queue in progress (Tafel, chronopoints: until the last Enter), CDL rows
not yet saved with "Zapisz analizę", the settings of an open Mini Origin, the curves on the
main plot. Backups can be switched off: Plik → Automatyczne kopie sesji.
"""
import gzip
import hashlib
import json
import os
import pickle
import threading
from datetime import datetime
from pathlib import Path

from PyQt5.QtCore import QObject, QSettings, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (QAction, QDialog, QDialogButtonBox, QLabel, QListWidget,
                             QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout)

ENABLED_KEY = 'session_backup/enabled'
KEEP = 5                              # copies of the running session (and kept crash copies)
INTERVAL_MS = 5 * 60 * 1000           # regular save, only when something changed
DELAY_MS = 3000                       # after an analysis, loading or a parameter change
SUFFIX = '.pkl.gz'
CRASH_TAG = '_po_awarii'
MARKER = 'sesja_trwa.json'


# ---- files ---------------------------------------------------------------------------------------
def default_folder() -> Path:
    """sesje/ in the folder of the program's data (the same as the reference electrodes file)."""
    from gui.configuration.config import user_folder
    return user_folder() / 'sesje'


def write_atomic(path, data: bytes):
    """Write to a temporary file next to the target, then swap it in: never a half-written file."""
    path = Path(path)
    temporary = path.with_name(path.name + '.tmp')
    with open(temporary, 'wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, path)


def load_session_file(path) -> dict:
    """A saved state: a plain pickle ("Zapisz stan programu…") or a gzip-compressed one (backups)."""
    data = Path(path).read_bytes()
    if data[:2] == b'\x1f\x8b':
        data = gzip.decompress(data)
    return pickle.loads(data)


def describe(state: dict) -> dict:
    """Short description of a state, shown in the questions and the list of copies."""
    samples = state.get('samples') or {}
    return {'experiments': len(state.get('dict_of_experiments') or {}),
            'samples': len(samples),
            'analyses': len(state.get('analyses') or [])}


def is_empty(state: dict) -> bool:
    info = describe(state)
    return info['experiments'] == 0 and info['analyses'] == 0


def info_text(info: dict) -> str:
    when = info.get('saved_at', '')
    try:
        when = datetime.fromisoformat(when).strftime('%Y-%m-%d %H:%M:%S')
    except (TypeError, ValueError):
        pass
    return (f"{when}: pomiarów {info.get('experiments', '?')} w próbkach: {info.get('samples', '?')}, "
            f"analiz {info.get('analyses', '?')}")


def _process_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


# ---- the backups ---------------------------------------------------------------------------------
class SessionBackup(QObject):
    """Automatic copies of the session of one main window. Inactive until start() is called."""

    saved = pyqtSignal(str)            # path of a written copy (emitted from the writing thread)
    failed = pyqtSignal(str)           # error message

    def __init__(self, window, folder=None, keep: int = KEEP, interval_ms: int = INTERVAL_MS,
                 delay_ms: int = DELAY_MS):
        super().__init__(window)
        self.window = window
        self.folder = Path(folder) if folder else None
        self.keep = keep
        self.active = False
        self._lock = threading.Lock()
        self._worker = None
        self._pending = None
        self._last_digest = None
        self._error_shown = False

        self.timer = QTimer(self)
        self.timer.setInterval(interval_ms)
        self.timer.timeout.connect(lambda: self.save_now('co kilka minut'))
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.setInterval(delay_ms)
        self.delay.timeout.connect(lambda: self.save_now(self._delayed_reason))
        self._delayed_reason = ''
        self.failed.connect(self._show_error)

        # menu entries (Plik)
        self.action_enabled = QAction('Automatyczne kopie sesji', window)
        self.action_enabled.setCheckable(True)
        self.action_enabled.setChecked(self.enabled())
        self.action_enabled.setToolTip('Co kilka minut i po każdej analizie zapisuje kopię sesji w folderze '
                                       'danych programu, żeby po awarii można było wrócić do pracy')
        self.action_enabled.toggled.connect(self.set_enabled)
        self.action_restore = QAction('Przywróć kopię automatyczną…', window)
        self.action_restore.setToolTip('Lista ostatnich automatycznych kopii sesji')
        self.action_restore.triggered.connect(self.show_restore_dialog)

    # ---- settings
    @staticmethod
    def enabled() -> bool:
        return QSettings().value(ENABLED_KEY, True, type=bool)

    def set_enabled(self, on: bool):
        QSettings().setValue(ENABLED_KEY, bool(on))
        if self.active and not on:
            self.timer.stop()
            self.delay.stop()
            self._remove_marker()
        elif self.active and on:
            self._write_marker()
            self.timer.start()

    def backup_folder(self) -> Path:
        if self.folder is None:
            self.folder = default_folder()
        return self.folder

    # ---- start and stop
    def start(self, ask: bool = True):
        """Check for a crashed session (and offer to restore it), then save regularly."""
        self.active = True
        folder = self.backup_folder()
        folder.mkdir(parents=True, exist_ok=True)
        from core import analysis_manager
        analysis_manager.register_on_added(self._analysis_added)
        panel = self.window.experiment_panel
        panel.parametersChanged.connect(lambda: self.request_save('zmiana parametrów'))
        panel.dataLoaded.connect(lambda: self.request_save('wczytanie plików'))
        if not self.enabled():
            return
        if self.previous_session_crashed() and ask:
            self.offer_restore()
        self._write_marker()
        self.timer.start()

    def stop(self):
        """Normal end of the program: one last copy, then the marker goes (no question next time)."""
        if not self.active:
            return
        from core import analysis_manager
        analysis_manager.unregister_on_added(self._analysis_added)
        self.timer.stop()
        self.delay.stop()
        if self.enabled():
            self.save_now('zamknięcie programu', wait=True)
        self.wait()
        self._remove_marker()
        self.active = False

    def _analysis_added(self, analysis):
        self.request_save('zapisana analiza')

    # ---- marker of a running session
    def _marker_path(self) -> Path:
        return self.backup_folder() / MARKER

    def _write_marker(self):
        info = {'pid': os.getpid(), 'started': datetime.now().isoformat(timespec='seconds')}
        try:
            write_atomic(self._marker_path(), json.dumps(info).encode('utf-8'))
        except OSError as error:
            self.failed.emit(f'Nie udało się zapisać znacznika sesji: {error}')

    def _remove_marker(self):
        try:
            self._marker_path().unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass

    def previous_session_crashed(self) -> bool:
        """The marker of an earlier session is still there and that program is not running."""
        path = self._marker_path()
        if not path.exists():
            return False
        try:
            pid = int(json.loads(path.read_text(encoding='utf-8')).get('pid', 0))
        except (OSError, ValueError, TypeError):
            pid = 0
        if pid and pid != os.getpid() and _process_alive(pid):
            return False                   # another window of the program is running now
        return True

    # ---- saving
    def request_save(self, reason: str):
        """Save a moment later (several changes in a row give one copy)."""
        if not (self.active and self.enabled()):
            return
        self._delayed_reason = reason
        self.delay.start()

    def save_now(self, reason: str = '', wait: bool = False) -> bool:
        """Take the state now (in the program, ~0.1 s) and write it in the background."""
        if not (self.active and self.enabled()):
            return False
        try:
            state = self.window.experiment_panel.session_state()
            if is_empty(state):
                return False
            data = pickle.dumps(state, protocol=pickle.HIGHEST_PROTOCOL)
        except Exception as error:
            self.failed.emit(f'Nie udało się przygotować kopii sesji: {type(error).__name__}: {error}')
            return False
        info = describe(state)
        info.update(saved_at=datetime.now().isoformat(timespec='seconds'), reason=reason)
        with self._lock:
            if self._worker is not None and self._worker.is_alive():
                self._pending = (data, info)          # only the newest waiting state is kept
            else:
                self._worker = threading.Thread(target=self._write_loop, args=(data, info), daemon=True)
                self._worker.start()
        if wait:
            self.wait()
        return True

    def save_after_error(self):
        """Called by the handler of unexpected errors; never raises."""
        try:
            self.save_now('nieoczekiwany błąd', wait=True)
        except Exception:
            pass

    def wait(self, timeout: float = 30.0):
        worker = self._worker
        if worker is not None:
            worker.join(timeout)

    def _write_loop(self, data, info):
        while True:
            try:
                self._write(data, info)
            except Exception as error:
                self.failed.emit(f'Nie udało się zapisać kopii sesji: {type(error).__name__}: {error}')
            with self._lock:
                if self._pending is None:
                    return
                data, info = self._pending
                self._pending = None

    def _write(self, data: bytes, info: dict):
        digest = hashlib.blake2b(data, digest_size=16).hexdigest()
        if digest == self._last_digest:
            return                                    # nothing changed since the last copy
        folder = self.backup_folder()
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.fromisoformat(info['saved_at']).strftime('%Y-%m-%d_%H-%M-%S')
        path = folder / f'sesja_{stamp}{SUFFIX}'
        number = 2
        while path.exists():
            path = folder / f'sesja_{stamp}_{number}{SUFFIX}'
            number += 1
        write_atomic(path, gzip.compress(data, compresslevel=1))
        write_atomic(self._info_path(path), json.dumps(info, ensure_ascii=False).encode('utf-8'))
        self._last_digest = digest
        self.rotate()
        self.saved.emit(str(path))

    @staticmethod
    def _info_path(path: Path) -> Path:
        return path.with_name(path.name + '.json')

    # ---- the copies on the disk
    def backups(self) -> list[tuple[Path, dict]]:
        """All copies, the newest first: (file, description)."""
        folder = self.backup_folder()
        if not folder.is_dir():
            return []
        found = []
        for path in folder.glob(f'sesja_*{SUFFIX}'):
            try:
                info = json.loads(self._info_path(path).read_text(encoding='utf-8'))
            except (OSError, ValueError):
                info = {'saved_at': datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec='seconds')}
            info['after_crash'] = CRASH_TAG in path.name
            found.append((path, info))
        found.sort(key=lambda item: (item[1].get('saved_at', ''), item[0].stat().st_mtime), reverse=True)
        return found

    def rotate(self):
        """Keep the newest copies: KEEP of the sessions and KEEP of those kept after a crash."""
        regular = [p for p, info in self.backups() if not info['after_crash']]
        crashed = [p for p, info in self.backups() if info['after_crash']]
        for path in regular[self.keep:] + crashed[self.keep:]:
            for file in (path, self._info_path(path)):
                try:
                    file.unlink()
                except OSError:
                    pass

    def keep_aside(self, path: Path) -> Path:
        """Rename a copy so the copies of the new session do not push it out."""
        if CRASH_TAG in path.name:
            return path
        target = path.with_name(path.name[:-len(SUFFIX)] + CRASH_TAG + SUFFIX)
        info = self._info_path(path)
        os.replace(path, target)
        if info.exists():
            os.replace(info, self._info_path(target))
        return target

    # ---- restoring
    def offer_restore(self) -> bool:
        """After a crash: ask whether to restore the newest copy."""
        copies = self.backups()
        if not copies:
            return False
        path, info = copies[0]
        box = QMessageBox(self.window)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle('Przywrócić poprzednią sesję?')
        box.setText('Program nie został poprawnie zamknięty (awaria, brak prądu albo wymuszone zamknięcie).\n\n'
                    'Przywrócić poprzednią sesję?')
        box.setInformativeText(f'Ostatnia kopia: {info_text(info)}.\n\n'
                               'Niezakończone kolejki analiz (Tafel, chronopunkty), niezapisane wiersze CDL, '
                               'ustawienia Mini Origin i krzywe na wykresie nie są w kopii.')
        restore = box.addButton('Przywróć', QMessageBox.AcceptRole)
        box.addButton('Nie teraz', QMessageBox.RejectRole)
        box.setDefaultButton(restore)
        box.exec()
        if box.clickedButton() is restore:
            return self.restore(path)
        # keep the copy: it stays in "Plik → Przywróć kopię automatyczną…"
        try:
            self.keep_aside(path)
        except OSError:
            pass
        return False

    def restore(self, path) -> bool:
        try:
            state = load_session_file(path)
        except Exception as error:
            QMessageBox.critical(self.window, 'Nie przywrócono sesji',
                                 f'Nie udało się wczytać kopii:\n{path}\n\n{type(error).__name__}: {error}')
            return False
        self.window.experiment_panel.apply_session_state(state)
        return True

    def show_restore_dialog(self):
        dialog = RestoreDialog(self, self.window)
        if dialog.exec() != QDialog.Accepted or dialog.chosen is None:
            return
        panel = self.window.experiment_panel
        if not is_empty(panel.session_state()):
            answer = QMessageBox.question(
                self.window, 'Zastąpić bieżącą sesję?',
                'Przywrócona kopia zastąpi wczytane teraz pomiary i analizy. Kontynuować?',
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        self.restore(dialog.chosen)

    def _show_error(self, message: str):
        """Shown once per session; later errors only go to the console."""
        print(message)
        if self._error_shown:
            return
        self._error_shown = True
        QMessageBox.warning(self.window, 'Kopia sesji',
                            message + '\n\nProgram działa dalej. Zapisz stan ręcznie: Plik → Zapisz stan programu…')


class RestoreDialog(QDialog):
    """The list of automatic copies, the newest first."""

    def __init__(self, backup: SessionBackup, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Przywróć kopię automatyczną')
        self.chosen = None
        self.backup = backup
        self.list = QListWidget()
        for path, info in backup.backups():
            text = info_text(info)
            if info.get('reason'):
                text += f" (zapis: {info['reason']})"
            if info.get('after_crash'):
                text += ' – po awarii'
            item = QListWidgetItem(text)
            item.setData(256, str(path))
            item.setToolTip(str(path))
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)
        self.list.itemDoubleClicked.connect(lambda _: self.accept())

        folder_button = QPushButton('Otwórz folder kopii')
        folder_button.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(backup.backup_folder()))))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText('Przywróć')
        buttons.button(QDialogButtonBox.Ok).setEnabled(self.list.count() > 0)
        buttons.button(QDialogButtonBox.Cancel).setText('Anuluj')
        buttons.addButton(folder_button, QDialogButtonBox.ActionRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        note = 'Kopie są zapisywane co kilka minut i po każdej analizie. Najnowsza jest na górze.'
        if not backup.enabled():
            note += '\nAutomatyczne kopie są teraz wyłączone (Plik → Automatyczne kopie sesji).'
        if not self.list.count():
            note = 'Nie ma jeszcze żadnych kopii automatycznych.'
        layout.addWidget(QLabel(note))
        layout.addWidget(self.list)
        layout.addWidget(buttons)
        self.resize(620, 320)

    def accept(self):
        item = self.list.currentItem()
        self.chosen = Path(item.data(256)) if item else None
        super().accept()
