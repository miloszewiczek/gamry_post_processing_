"""
Starting DearEIS (gui/integrations/deareis.py). DearEIS itself is never started: small stand-in scripts
are used instead, and the program's settings are replaced by a temporary file.
"""
import shutil
import stat
import sys
from pathlib import Path

import pytest
from PyQt5.QtCore import QSettings

from conftest import input_files

pytestmark = pytest.mark.skipif(sys.platform == 'win32', reason='stand-in programs are shell scripts')


def make_program(path: Path, body: str = 'exit 0') -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'#!/bin/sh\n{body}\n')
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


@pytest.fixture
def deareis(qapp, tmp_path, monkeypatch):
    """The module with temporary settings and log, no DearEIS on PATH or in the standard place."""
    from gui.integrations import deareis as module
    settings = QSettings(str(tmp_path / 'settings.ini'), QSettings.IniFormat)
    monkeypatch.setattr(module, 'settings', lambda: settings)
    monkeypatch.setattr(module, 'LOG_FILE', tmp_path / 'deareis.log')
    monkeypatch.setattr(module.shutil, 'which', lambda name: None)
    monkeypatch.setattr(module, 'standard_locations', lambda: [tmp_path / 'home' / '.local' / 'bin' / 'deareis'])
    monkeypatch.setattr(module, 'find_uv', lambda: None)
    module._running.clear()
    return module


def answers(*replies):
    """A stand-in for a question function: returns the given replies in turn."""
    replies = list(replies)
    return lambda *args, **kwargs: replies.pop(0)


def never_asked(*args, **kwargs):
    raise AssertionError('the user should not have been asked')


# ---------- finding DearEIS

def test_found_on_path(deareis, tmp_path, monkeypatch):
    program = make_program(tmp_path / 'bin' / 'deareis')
    monkeypatch.setattr(deareis.shutil, 'which', lambda name: str(program) if name == 'deareis' else None)
    monkeypatch.setattr(deareis, 'ask_when_not_found', never_asked)
    assert deareis.resolve_command(None) == [str(program)]


def test_found_in_standard_location(deareis, tmp_path, monkeypatch):
    program = make_program(tmp_path / 'home' / '.local' / 'bin' / 'deareis')
    monkeypatch.setattr(deareis, 'ask_when_not_found', never_asked)
    assert deareis.resolve_command(None) == [str(program)]


def test_standard_location_is_in_the_home_folder_of_the_current_user(qapp):
    from gui.integrations import deareis
    assert all(Path.home() in p.parents for p in deareis.standard_locations())


def test_saved_program_is_used_first_and_ignored_when_gone(deareis, tmp_path, monkeypatch):
    saved = make_program(tmp_path / 'chosen' / 'deareis')
    on_path = make_program(tmp_path / 'bin' / 'deareis')
    monkeypatch.setattr(deareis.shutil, 'which', lambda name: str(on_path))
    deareis.settings().setValue(deareis.SETTINGS_PROGRAM, str(saved))
    assert deareis.resolve_command(None) == [str(saved)]
    saved.unlink()
    assert deareis.resolve_command(None) == [str(on_path)]


def test_not_found_and_cancelled(deareis, monkeypatch):
    monkeypatch.setattr(deareis, 'ask_when_not_found', answers('cancel'))
    assert deareis.open_deareis(None, []) is None


def test_chosen_program_is_remembered(deareis, tmp_path, monkeypatch):
    program = make_program(tmp_path / 'somewhere' / 'deareis')
    monkeypatch.setattr(deareis, 'ask_when_not_found', answers('choose'))
    monkeypatch.setattr(deareis, 'choose_program_file', answers(str(program)))
    assert deareis.resolve_command(None) == [str(program)]

    monkeypatch.setattr(deareis, 'ask_when_not_found', never_asked)
    assert deareis.resolve_command(None) == [str(program)]


def test_choosing_a_file_that_is_not_a_program(deareis, tmp_path, monkeypatch, messages):
    text_file = tmp_path / 'notes.txt'
    text_file.write_text('x')
    monkeypatch.setattr(deareis, 'ask_when_not_found', answers('choose', 'cancel'))
    monkeypatch.setattr(deareis, 'choose_program_file', answers(str(text_file)))
    assert deareis.resolve_command(None) is None
    assert [title for _, title, _ in messages] == ['To nie jest program']
    assert deareis.settings().value(deareis.SETTINGS_PROGRAM, '') == ''


def test_install_help(deareis, monkeypatch, messages):
    monkeypatch.setattr(deareis, 'ask_when_not_found', answers('help', 'cancel'))
    assert deareis.resolve_command(None) is None
    assert messages == [('information', 'Jak zainstalować DearEIS', deareis.INSTALL_HELP)]


def test_run_through_uv(deareis, tmp_path, monkeypatch):
    uv = make_program(tmp_path / 'venv' / 'bin' / 'uv')
    monkeypatch.setattr(deareis, 'find_uv', lambda: str(uv))
    monkeypatch.setattr(deareis, 'ask_when_not_found', answers('uv'))
    assert deareis.resolve_command(None) == [str(uv), 'tool', 'run', '--python', deareis.UV_PYTHON, 'deareis']


def test_uv_next_to_python_is_found(qapp, tmp_path, monkeypatch):
    from gui.integrations import deareis
    uv = make_program(tmp_path / 'venv' / 'bin' / 'uv')
    monkeypatch.setattr(deareis.shutil, 'which', lambda name: None)
    monkeypatch.setattr(deareis.sys, 'executable', str(tmp_path / 'venv' / 'bin' / 'python'))
    assert deareis.find_uv() == str(uv)


# ---------- data files

@pytest.fixture
def moved_files(tmp_path):
    """Two EIS files that were loaded from a folder that no longer exists, and their new folder."""
    new_folder = tmp_path / 'moved'
    new_folder.mkdir()
    originals = input_files('EIS_POTENTIAL_*.DTA')[:2]
    for f in originals:
        shutil.copy(f, new_folder / f.name)
    old_paths = [str(tmp_path / 'old_folder' / f.name) for f in originals]
    return old_paths, new_folder


def test_existing_files_are_used_as_they_are(deareis, monkeypatch):
    files = [str(f) for f in input_files('EIS_POTENTIAL_*.DTA')[:2]]
    monkeypatch.setattr(deareis, 'ask_about_missing_files', never_asked)
    assert deareis.resolve_data_files(None, files) == files


def test_missing_files_are_found_in_the_chosen_folder(deareis, monkeypatch, moved_files):
    old_paths, new_folder = moved_files
    monkeypatch.setattr(deareis, 'ask_about_missing_files', answers('folder'))
    monkeypatch.setattr(deareis, 'choose_data_folder', answers(str(new_folder)))
    expected = [str(new_folder / Path(p).name) for p in old_paths]
    assert deareis.resolve_data_files(None, old_paths) == expected

    monkeypatch.setattr(deareis, 'ask_about_missing_files', never_asked)   # the folder is remembered
    assert deareis.resolve_data_files(None, old_paths) == expected


def test_some_files_missing_open_without_them(deareis, monkeypatch, moved_files):
    old_paths, _ = moved_files
    existing = str(input_files('EIS_POTENTIAL_*.DTA')[0])
    asked = []

    def ask(parent, missing, any_found):
        asked.append((missing, any_found))
        return 'without'
    monkeypatch.setattr(deareis, 'ask_about_missing_files', ask)
    assert deareis.resolve_data_files(None, [existing] + old_paths) == [existing]
    assert asked == [(old_paths, True)]


def test_missing_files_cancel(deareis, monkeypatch, moved_files):
    old_paths, _ = moved_files
    monkeypatch.setattr(deareis, 'ask_about_missing_files', answers('cancel'))
    program = make_program(Path(deareis.standard_locations()[0]))
    assert program.exists()
    assert deareis.open_deareis(None, old_paths) is None


# ---------- starting

def test_files_are_passed_to_deareis(deareis, tmp_path):
    received = tmp_path / 'arguments.txt'
    make_program(Path(deareis.standard_locations()[0]), f'for a in "$@"; do echo "$a"; done > "{received}"')
    files = [str(f) for f in input_files('EIS_POTENTIAL_*.DTA')[:2]]
    process = deareis.open_deareis(None, files)
    assert process.wait(timeout=10) == 0
    assert received.read_text().splitlines() == ['-d', *files]


def test_without_files_deareis_opens_empty(deareis, tmp_path):
    received = tmp_path / 'arguments.txt'
    make_program(Path(deareis.standard_locations()[0]), f'for a in "$@"; do echo "$a"; done > "{received}"')
    process = deareis.open_deareis(None, [])
    assert process.wait(timeout=10) == 0
    assert received.read_text() == ''


def immediate_timer(monkeypatch, deareis):
    class Timer:
        @staticmethod
        def singleShot(ms, function):
            function()
    monkeypatch.setattr(deareis, 'QTimer', Timer)


def test_early_failure_is_reported(deareis, tmp_path, monkeypatch, messages):
    program = make_program(tmp_path / 'bin' / 'deareis', 'echo "ModuleNotFoundError: dearpygui"; exit 3')
    process = deareis.start(None, [str(program)])
    process.wait(timeout=10)
    immediate_timer(monkeypatch, deareis)
    deareis.watch(None, process, remaining_ms=deareis.CHECK_DURATION_MS)
    assert len(messages) == 1
    kind, title, text = messages[0]
    assert title == 'DearEIS zakończył się błędem'
    assert 'kod błędu 3' in text and 'ModuleNotFoundError: dearpygui' in text
    assert process not in deareis._running


def test_normal_exit_is_not_reported(deareis, tmp_path, monkeypatch, messages):
    process = deareis.start(None, [str(make_program(tmp_path / 'bin' / 'deareis'))])
    process.wait(timeout=10)
    immediate_timer(monkeypatch, deareis)
    deareis.watch(None, process, remaining_ms=deareis.CHECK_DURATION_MS)
    assert messages == [] and process not in deareis._running


def test_program_that_cannot_start(deareis, tmp_path, messages):
    assert deareis.start(None, [str(tmp_path / 'missing' / 'deareis')]) is None
    assert [title for _, title, _ in messages] == ['Nie udało się uruchomić DearEIS']


# ---------- the dialogs themselves (built for real, closed without a choice)

def test_dialogs_can_be_built(qapp, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox
    from gui.integrations import deareis
    monkeypatch.setattr(QMessageBox, 'exec_', lambda self: 0)
    assert deareis.ask_when_not_found(None, '/old/deareis', uv='/venv/bin/uv') == 'cancel'
    assert deareis.ask_when_not_found(None, '', uv=None) == 'cancel'
    assert deareis.ask_about_missing_files(None, [f'/x/f{i}.DTA' for i in range(20)], any_found=True) == 'cancel'


# ---------- the main window

def test_main_window_passes_only_selected_eis_files(main_window, monkeypatch):
    from gui.integrations import deareis
    panel = main_window.experiment_panel
    eis = input_files('EIS_POTENTIAL_*.DTA')[:2]
    panel.load_data(eis + input_files('HER_#1_*.DTA')[:1])
    calls = []
    monkeypatch.setattr(deareis, 'open_deareis', lambda parent, files: calls.append((parent, files)))

    panel.tree_view.selectAll()
    panel.open_deareis()                               # menu Analysis, Alt+6
    panel.tree_view.clearSelection()
    panel.open_deareis()                               # nothing selected: DearEIS opens empty
    eis_experiments = [e for e in main_window.manager.dict_of_experiments.values() if e.file_path in map(str, eis)]
    panel.open_deareis(eis_experiments[:1])            # context menu of an EIS experiment

    assert [sorted(files) for _, files in calls] == [sorted(map(str, eis)), [], [eis_experiments[0].file_path]]
    assert all(parent is panel for parent, _ in calls)
