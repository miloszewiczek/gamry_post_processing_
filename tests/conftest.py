"""
Shared fixtures for the test suite.

The tests read measurement files from input/ (already part of the repository); they never modify
them. Anything a test writes (HDF5, pickle, Excel, modified copies of .DTA files) goes to pytest's
temporary directory. Qt runs with the 'offscreen' platform, so no windows appear.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'input'
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest


def input_files(pattern: str) -> list[Path]:
    """Non-empty files from input/ matching a glob pattern; skips the test if there are none."""
    files = sorted(f for f in INPUT.glob(pattern) if f.stat().st_size > 0)
    if not files:
        pytest.skip(f'no files matching {pattern} in input/')
    return files


def load_experiments(pattern: str, process: bool = True):
    """Experiments created from input/ files (one loader, so IDs are unique)."""
    from core import ExperimentLoader
    loader = ExperimentLoader()
    experiments = [loader.create_experiment(str(f)) for f in input_files(pattern)]
    if process:
        for e in experiments:
            e.load_all()
            e.process_data()
    return experiments


@pytest.fixture(scope='session', autouse=True)
def run_from_project_root():
    """Some code uses paths relative to the working directory; run as from the project root."""
    previous = os.getcwd()
    os.chdir(ROOT)
    yield
    os.chdir(previous)


@pytest.fixture(scope='session', autouse=True)
def separate_settings(tmp_path_factory):
    """Settings written by tests go to a temporary file, never to the user's own program settings."""
    from PyQt5.QtCore import QCoreApplication, QSettings
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path_factory.mktemp('settings')))
    QCoreApplication.setOrganizationName('GamryProcesserTests')
    QCoreApplication.setApplicationName('Tests')
    # standard folders (e.g. the folder of session copies) point to a test location, never the user's
    from PyQt5.QtCore import QStandardPaths
    QStandardPaths.setTestModeEnabled(True)
    # the program's data (reference electrodes, session copies) go to a temporary folder too
    from gui.configuration.config import USER_FOLDER_ENV, references
    os.environ[USER_FOLDER_ENV] = str(tmp_path_factory.mktemp('dane_programu'))
    references.reload()
    yield


@pytest.fixture(scope='session')
def qapp():
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def messages(monkeypatch):
    """Replace message boxes with a recorder: list of (kind, title, text). Questions answer Yes."""
    from PyQt5.QtWidgets import QMessageBox
    shown = []

    def recorder(kind):
        def record(*args, **kwargs):
            title = args[1] if len(args) > 1 else kwargs.get('title', '')
            text = args[2] if len(args) > 2 else kwargs.get('text', '')
            shown.append((kind, title, text))
            return QMessageBox.Ok
        return staticmethod(record)

    for kind in ('information', 'warning', 'critical'):
        monkeypatch.setattr(QMessageBox, kind, recorder(kind))
    monkeypatch.setattr(QMessageBox, 'question', staticmethod(lambda *a, **k: QMessageBox.Yes))
    return shown


@pytest.fixture
def analyses(monkeypatch):
    """The global analysis manager, emptied for the test and answering name prompts with 'test'."""
    from core import analysis_manager
    monkeypatch.setattr(analysis_manager, '_analyses', [])
    monkeypatch.setattr(analysis_manager, '_on_analysis_added_callbacks', [])
    monkeypatch.setattr(analysis_manager, '_on_cleared_callbacks', [])
    monkeypatch.setattr(analysis_manager, 'ask_for_analysis_name', lambda *a, **k: 'test')
    return analysis_manager


@pytest.fixture
def no_modal_dialogs(monkeypatch):
    """Dialogs that call exec() in their constructor return immediately."""
    from PyQt5.QtWidgets import QDialog
    monkeypatch.setattr(QDialog, 'exec', lambda self: 0)
    monkeypatch.setattr(QDialog, 'exec_', lambda self: 0)


@pytest.fixture
def main_window(qapp, messages, analyses):
    import main_app
    window = main_app.MainWindow([])
    yield window
    window.close()
    window.deleteLater()
