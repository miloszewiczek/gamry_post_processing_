"""Automatic copies of the session and restoring them after a crash (gui/session_backup.py)."""
import gzip
import json
import os
import pickle
import subprocess
import sys
import textwrap

import pandas as pd
import pytest
from PyQt5.QtWidgets import QMessageBox

from conftest import ROOT, input_files


@pytest.fixture
def window(main_window, tmp_path):
    """Main window with 3 LSV files loaded, an analysis, and copies going to a temporary folder."""
    from core.experiments.analysis import MeanAnalysis
    panel = main_window.experiment_panel
    panel.load_data(input_files('HER_#1_*.DTA')[:3])
    main_window.analysis_manager.add_analysis(MeanAnalysis(name='Średnia 1', data={'Mean': pd.DataFrame({'a': [1, 2]})}))
    backup = main_window.session_backup
    backup.folder = tmp_path / 'sesje'
    return main_window, backup


def choose(monkeypatch, button_text):
    """Answer the "Przywrócić poprzednią sesję?" question with a button."""
    def fake_exec(box):
        next(b for b in box.buttons() if b.text() == button_text).click()
        return 0
    monkeypatch.setattr(QMessageBox, 'exec', fake_exec)


def new_window(tmp_path):
    import main_app
    second = main_app.MainWindow([])
    second.session_backup.folder = tmp_path / 'sesje'
    return second


def test_copy_is_compressed_safe_and_complete(window):
    main_window, backup = window
    backup.start(ask=False)
    assert backup.save_now('test', wait=True)
    (path, info), = backup.backups()
    assert path.name.endswith('.pkl.gz') and path.read_bytes()[:2] == b'\x1f\x8b'
    assert not list(backup.folder.glob('*.tmp'))                        # nothing half-written left
    state = pickle.loads(gzip.decompress(path.read_bytes()))
    assert len(state['dict_of_experiments']) == 3 and len(state['analyses']) == 1
    assert info['experiments'] == 3 and info['analyses'] == 1 and info['reason'] == 'test'
    assert json.loads((backup.folder / 'sesja_trwa.json').read_text())['pid'] == os.getpid()
    backup.stop()
    assert not (backup.folder / 'sesja_trwa.json').exists()             # normal end: no question next time


def test_unchanged_session_is_not_saved_again_and_only_five_copies_kept(window, monkeypatch):
    import gui.session_backup as sb
    main_window, backup = window
    backup.start(ask=False)
    backup.save_now('1', wait=True)
    backup.save_now('2', wait=True)
    assert len(backup.backups()) == 1
    for n in range(7):
        main_window.experiment_panel.manager.samples[next(iter(main_window.manager.samples))].user_tag = f't{n}'
        backup._last_digest = None if n == 0 else backup._last_digest
        backup.save_now(f'zmiana {n}', wait=True)
    assert len(backup.backups()) == 5
    backup.stop()


def test_failed_write_keeps_the_previous_copy(window, monkeypatch, qapp):
    main_window, backup = window
    backup.start(ask=False)
    backup.save_now('pierwsza', wait=True)
    (first, _), = backup.backups()
    content = first.read_bytes()
    errors = []
    backup.failed.disconnect()
    backup.failed.connect(errors.append)
    monkeypatch.setattr(os, 'replace', lambda *a: (_ for _ in ()).throw(OSError('dysk pełny')))
    sample = next(iter(main_window.manager.samples.values()))
    sample.user_tag = 'zmienione'
    backup.save_now('druga', wait=True)
    qapp.processEvents()                       # the message comes from the writing thread
    assert errors and 'dysk pełny' in errors[0]
    assert first.read_bytes() == content                                  # the old copy is intact
    monkeypatch.undo()
    backup.stop()


def test_switched_off_writes_nothing(window):
    main_window, backup = window
    backup.action_enabled.setChecked(False)
    backup.start()
    assert not backup.save_now('test', wait=True)
    assert not backup.backups() and not (backup.folder / 'sesja_trwa.json').exists()
    backup.action_enabled.setChecked(True)                               # back on: copies are made
    assert backup.save_now('test', wait=True) and len(backup.backups()) == 1
    backup.stop()


def test_after_a_crash_the_session_is_restored(window, tmp_path, monkeypatch):
    main_window, backup = window
    backup.start(ask=False)
    backup.save_now('test', wait=True)
    # crash: no stop(), the marker stays; a dead process ID in it
    marker = backup.folder / 'sesja_trwa.json'
    marker.write_text(json.dumps({'pid': 999999, 'started': '2026-12-06T10:00:00'}))

    second = new_window(tmp_path)
    choose(monkeypatch, 'Przywróć')
    second.session_backup.start()
    assert len(second.manager.dict_of_experiments) == 3
    assert [a.name for a in second.analysis_manager.get_all()] == ['Średnia 1']
    assert second.experiment_panel.model.rowCount() == 1
    second.session_backup.stop()


def test_not_now_keeps_the_copy_aside(window, tmp_path, monkeypatch):
    main_window, backup = window
    backup.start(ask=False)
    backup.save_now('test', wait=True)
    (backup.folder / 'sesja_trwa.json').write_text(json.dumps({'pid': 999999}))

    second = new_window(tmp_path)
    choose(monkeypatch, 'Nie teraz')
    second.session_backup.start()
    assert not second.manager.dict_of_experiments
    copies = second.session_backup.backups()
    assert len(copies) == 1 and copies[0][1]['after_crash'] and '_po_awarii' in copies[0][0].name
    second.session_backup.stop()


def test_another_running_program_is_not_a_crash(window):
    main_window, backup = window
    backup.folder.mkdir(parents=True)
    (backup.folder / 'sesja_trwa.json').write_text(json.dumps({'pid': os.getppid()}))   # a live process
    assert not backup.previous_session_crashed()


def test_restore_replaces_the_analyses_instead_of_doubling_them(window, tmp_path, monkeypatch):
    import gui.experiment_panel as experiment_panel
    main_window, backup = window
    panel = main_window.experiment_panel
    state = tmp_path / 'stan'
    monkeypatch.setattr(experiment_panel, 'get_save_filename', lambda *a, **k: state)
    panel.save_to_pickle()
    plain = pickle.loads((tmp_path / 'stan.pkl').read_bytes())           # the same format as before
    assert set(plain) == {'samples', 'analyses', 'dict_of_experiments'}
    monkeypatch.setattr(experiment_panel, 'get_file', lambda *a, **k: tmp_path / 'stan.pkl')
    panel.restore_pickle(None)
    panel.restore_pickle(None)
    assert len(main_window.analysis_manager.get_all()) == 1
    assert main_window.analysis_window.model.rowCount() == 1


def test_automatic_copy_opens_with_open_saved_state(window, tmp_path, monkeypatch):
    import gui.experiment_panel as experiment_panel
    main_window, backup = window
    backup.start(ask=False)
    backup.save_now('test', wait=True)
    (path, _), = backup.backups()
    backup.stop()
    second = new_window(tmp_path)
    monkeypatch.setattr(experiment_panel, 'get_file', lambda *a, **k: path)
    second.experiment_panel.restore_pickle(None)
    assert len(second.manager.dict_of_experiments) == 3


def test_analyses_get_metadata_without_changing_their_tables(analyses):
    from core.experiments.analysis import MeanAnalysis
    table = pd.DataFrame({'a': [1.0]})
    analysis = MeanAnalysis(name='m', data={'Mean': table}, metadata={'parameters': {'curve': 0}})
    analyses.add_analysis(analysis)
    assert analysis.metadata['type'] == 'MeanAnalysis' and analysis.metadata['parameters'] == {'curve': 0}
    assert 'created_at' in analysis.metadata and analysis.get_data() == {'Mean': table}
    old = MeanAnalysis.__new__(MeanAnalysis)                              # restored from an old saved state
    old.__dict__.update(name='old', data={'Mean': table}, dictionary={})
    analyses.add_analysis(old)
    assert old.metadata['type'] == 'MeanAnalysis'


def test_real_crash_of_the_program(tmp_path, qapp, monkeypatch):
    """A separate program loads files, makes a copy and is killed; the next start restores it."""
    folder = tmp_path / 'sesje'
    script = textwrap.dedent(f'''
        import os, sys
        sys.path.insert(0, {str(ROOT)!r})
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
        from PyQt5.QtWidgets import QApplication
        from PyQt5.QtCore import QSettings
        QSettings.setDefaultFormat(QSettings.IniFormat)
        QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, {str(tmp_path / 'ustawienia')!r})
        app = QApplication([])
        import main_app
        from pathlib import Path
        window = main_app.MainWindow([])
        window.session_backup.folder = Path({str(folder)!r})
        window.session_backup.start(ask=False)
        files = sorted(Path({str(ROOT / 'input')!r}).glob('HER_#1_#[123].DTA'))
        window.experiment_panel.load_data(files)
        window.session_backup.save_now('test', wait=True)
        os._exit(1)            # sudden end: no closing, no clean-up (like a crash or a power cut)
    ''')
    result = subprocess.run([sys.executable, '-c', script], cwd=ROOT, timeout=60, capture_output=True, text=True)
    assert result.returncode == 1, result.stderr[-2000:]
    assert (folder / 'sesja_trwa.json').exists()

    second = new_window(tmp_path)
    assert second.session_backup.previous_session_crashed()
    choose(monkeypatch, 'Przywróć')
    second.session_backup.start()
    assert len(second.manager.dict_of_experiments) == 3
    second.session_backup.stop()
