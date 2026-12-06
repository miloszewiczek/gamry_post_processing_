"""
Start the external program DearEIS (impedance analysis), optionally with Gamry .DTA files.

DearEIS is looked up without any hard-coded user path, in this order:
  1. the program chosen earlier by the user (remembered in QSettings),
  2. the `deareis` command on the system PATH,
  3. the standard install location of `uv tool install` / `pipx install` in the user's home folder.
If it is not found, the user is told where the program looked and can pick the program file,
read how to install it, or (when uv is available) run it through `uv tool run`.

Data files are passed as `deareis -d file1.DTA file2.DTA` (DearEIS creates a new project with them).
Files that no longer exist where they were loaded from are looked up by name in a folder the user
points to (remembered as well).
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PyQt5.QtCore import QSettings, QTimer
from PyQt5.QtWidgets import QFileDialog, QMessageBox

SETTINGS_PROGRAM = 'deareis/program_path'
SETTINGS_DATA_FOLDER = 'deareis/data_folder'

# DearEIS needs a Python version its GUI library (Dear PyGui) has packages for; 3.12 is known to work.
UV_PYTHON = '3.12'

WINDOWS = sys.platform == 'win32'
LOG_FILE = Path(tempfile.gettempdir()) / 'gamry_processer_deareis.log'
CHECK_INTERVAL_MS = 2000      # how often a just started DearEIS is checked for an early failure
CHECK_DURATION_MS = 60000     # how long (uv may first download DearEIS: use CHECK_DURATION_UV_MS)
CHECK_DURATION_UV_MS = 600000
MAX_LISTED_FILES = 15

INSTALL_HELP = (
    'DearEIS to darmowy program do analizy widm impedancyjnych (https://vyrjana.github.io/DearEIS/).\n\n'
    'Najprościej zainstalować go przez uv (https://docs.astral.sh/uv/):\n'
    f'    uv tool install --python {UV_PYTHON} deareis\n\n'
    'albo przez pipx:\n'
    '    pipx install deareis\n\n'
    'Oba sposoby umieszczają polecenie "deareis" w folderze .local/bin w Twoim folderze domowym, '
    'gdzie Gamry Processer je znajdzie. Jeśli DearEIS jest zainstalowany gdzie indziej, wybierz '
    '"Wskaż program..." i wskaż plik programu deareis.'
)

# Processes started in this session, kept so they can be checked for an early failure.
_running = []


def settings() -> QSettings:
    return QSettings()


def program_name() -> str:
    return 'deareis.exe' if WINDOWS else 'deareis'


def is_runnable(path) -> bool:
    """True for an existing file that may be executed."""
    if not path:
        return False
    path = Path(path)
    return path.is_file() and os.access(path, os.X_OK)


def standard_locations() -> list[Path]:
    """Where `uv tool install` and `pipx install` put the deareis command (macOS, Linux and Windows)."""
    return [Path.home() / '.local' / 'bin' / program_name()]


def find_deareis(saved_path: str = '') -> str | None:
    """Path of the DearEIS program, or None when it cannot be found."""
    if is_runnable(saved_path):
        return str(saved_path)
    on_path = shutil.which('deareis')
    if on_path:
        return on_path
    for location in standard_locations():
        if is_runnable(location):
            return str(location)
    return None


def find_uv() -> str | None:
    """Path of uv: on the system PATH or next to the Python running this program (e.g. in .venv)."""
    on_path = shutil.which('uv')
    if on_path:
        return on_path
    next_to_python = Path(sys.executable).parent / ('uv.exe' if WINDOWS else 'uv')
    return str(next_to_python) if is_runnable(next_to_python) else None


def searched_places(saved_path: str = '') -> list[str]:
    places = []
    if saved_path:
        places.append(f'program wskazany wcześniej: {saved_path} (już go tam nie ma)')
    places.append('polecenie "deareis" w systemie (PATH)')
    places += [str(location) for location in standard_locations()]
    return places


def locate_files(paths, folders) -> tuple[list[str], list[str]]:
    """
    Split data files into (found, missing). A file that is not where it was loaded from is
    looked up by its name in the given folders.
    """
    found, missing = [], []
    for path in paths:
        path = Path(path)
        if path.is_file():
            found.append(str(path))
            continue
        for folder in folders:
            candidate = Path(folder) / path.name if folder else None
            if candidate is not None and candidate.is_file():
                found.append(str(candidate))
                break
        else:
            missing.append(str(path))
    return found, missing


def listed(paths) -> str:
    names = [f'• {Path(p).name}' for p in paths[:MAX_LISTED_FILES]]
    if len(paths) > MAX_LISTED_FILES:
        names.append(f'... i {len(paths) - MAX_LISTED_FILES} więcej')
    return '\n'.join(names)


# ---------- questions to the user (separate functions, so the tests can answer them)

def ask_when_not_found(parent, saved_path: str, uv: str | None) -> str:
    """Returns 'choose', 'uv', 'help' or 'cancel'."""
    box = QMessageBox(QMessageBox.Warning, 'Nie znaleziono DearEIS',
                      'Nie znaleziono programu DearEIS.', QMessageBox.NoButton, parent)
    places = '\n'.join(f'• {p}' for p in searched_places(saved_path))
    text = f'Sprawdzono:\n{places}\n\nWskaż plik programu deareis albo zainstaluj DearEIS.'
    if uv:
        text += f'\n\nDearEIS można też uruchomić przez uv ({uv}). Za pierwszym razem uv pobierze go z internetu, co może potrwać kilka minut.'
    box.setInformativeText(text)
    buttons = {box.addButton('Wskaż program...', QMessageBox.AcceptRole): 'choose'}
    if uv:
        buttons[box.addButton('Uruchom przez uv', QMessageBox.AcceptRole)] = 'uv'
    buttons[box.addButton('Jak zainstalować', QMessageBox.HelpRole)] = 'help'
    buttons[box.addButton(QMessageBox.Cancel)] = 'cancel'
    box.exec_()
    return buttons.get(box.clickedButton(), 'cancel')


def choose_program_file(parent) -> str:
    file_filter = 'Programy (*.exe);;Wszystkie pliki (*)' if WINDOWS else 'Wszystkie pliki (*)'
    path, _ = QFileDialog.getOpenFileName(parent, 'Wskaż program DearEIS', str(Path.home()), file_filter)
    return path


def ask_about_missing_files(parent, missing: list[str], any_found: bool) -> str:
    """Returns 'folder', 'without' (open DearEIS without the missing files) or 'cancel'."""
    box = QMessageBox(QMessageBox.Warning, 'Nie znaleziono plików z danymi',
                      f'Plików nie ma już tam, skąd zostały wczytane ({len(missing)}):', QMessageBox.NoButton, parent)
    box.setInformativeText(f'{listed(missing)}\n\nWskaż folder, w którym są teraz.')
    buttons = {box.addButton('Wskaż folder...', QMessageBox.AcceptRole): 'folder'}
    if any_found:
        buttons[box.addButton('Otwórz bez nich', QMessageBox.DestructiveRole)] = 'without'
    buttons[box.addButton(QMessageBox.Cancel)] = 'cancel'
    box.exec_()
    return buttons.get(box.clickedButton(), 'cancel')


def choose_data_folder(parent, start: str) -> str:
    return QFileDialog.getExistingDirectory(parent, 'Folder z plikami EIS', start or str(Path.home()))


# ---------- the steps

def resolve_command(parent) -> list[str] | None:
    """The command that starts DearEIS, asking the user when needed; None when cancelled."""
    store = settings()
    saved = store.value(SETTINGS_PROGRAM, '', type=str)
    program = find_deareis(saved)
    while program is None:
        uv = find_uv()
        choice = ask_when_not_found(parent, saved, uv)
        if choice == 'choose':
            path = choose_program_file(parent)
            if not path:
                continue
            if not is_runnable(path):
                QMessageBox.warning(parent, 'To nie jest program',
                                    f'Tego pliku nie da się uruchomić jako programu:\n{path}\n\n'
                                    'Wskaż plik programu "deareis" (na Windows: deareis.exe).')
                continue
            store.setValue(SETTINGS_PROGRAM, path)
            program = path
        elif choice == 'uv':
            return [uv, 'tool', 'run', '--python', UV_PYTHON, 'deareis']
        elif choice == 'help':
            QMessageBox.information(parent, 'Jak zainstalować DearEIS', INSTALL_HELP)
        else:
            return None
    return [program]


def resolve_data_files(parent, paths) -> list[str] | None:
    """Existing paths of the data files, asking for their folder when needed; None when cancelled."""
    if not paths:
        return []
    store = settings()
    folders = [store.value(SETTINGS_DATA_FOLDER, '', type=str)]
    found, missing = locate_files(paths, folders)
    while missing:
        choice = ask_about_missing_files(parent, missing, any_found=bool(found))
        if choice == 'folder':
            folder = choose_data_folder(parent, folders[-1])
            if folder:
                store.setValue(SETTINGS_DATA_FOLDER, folder)
                folders.append(folder)
                found, missing = locate_files(paths, folders)
        elif choice == 'without':
            break
        else:
            return None
    return found


def start(parent, command: list[str]):
    """Start DearEIS as a separate program and watch it for an early failure."""
    try:
        with open(LOG_FILE, 'w', encoding='utf-8') as log:
            extra = ({'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS
                     else {'start_new_session': True})
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, **extra)
    except OSError as error:
        QMessageBox.critical(parent, 'Nie udało się uruchomić DearEIS',
                             f'Polecenie:\n{" ".join(command)}\n\n{error}')
        return None
    _running.append(process)
    duration = CHECK_DURATION_UV_MS if command[1:3] == ['tool', 'run'] else CHECK_DURATION_MS
    watch(parent, process, remaining_ms=duration)
    return process


def watch(parent, process, remaining_ms: int):
    """Check the process every few seconds; report if it ends with an error."""
    def check():
        code = process.poll()
        if code is None:
            if remaining_ms > CHECK_INTERVAL_MS:
                watch(parent, process, remaining_ms - CHECK_INTERVAL_MS)
            else:
                _forget(process)
            return
        _forget(process)
        if code != 0:
            report_failure(parent, code)
    QTimer.singleShot(CHECK_INTERVAL_MS, check)


def _forget(process):
    if process in _running:
        _running.remove(process)


def log_tail(lines: int = 20) -> str:
    try:
        text = LOG_FILE.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''
    return '\n'.join(text.strip().splitlines()[-lines:])


def report_failure(parent, code: int):
    tail = log_tail()
    QMessageBox.warning(parent, 'DearEIS zakończył się błędem',
                        f'DearEIS zamknął się zaraz po uruchomieniu (kod błędu {code}).\n\n'
                        f'Ostatnie komunikaty:\n{tail or "(brak)"}\n\nPełny zapis: {LOG_FILE}')


def open_deareis(parent, data_files=()):
    """Find DearEIS, check the data files and start it. Returns the process, or None."""
    command = resolve_command(parent)
    if command is None:
        return None
    files = resolve_data_files(parent, list(data_files))
    if files is None:
        return None
    if files:
        command += ['-d', *files]
    return start(parent, command)
