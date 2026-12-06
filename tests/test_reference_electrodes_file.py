"""Reference electrodes in the user's file, outside the repository (gui/configuration/config.py)."""
import json

import pytest

from gui.configuration import config

ELECTRODE = {'AgCl/Ag (3M KCl)': {'TEST': {'2026-12-01 10:00:00': {
    'filepath': 'OCP.DTA', 'time at offset [s]': 100.0, 'calibration offset [V]': 0.012, 'notes': None}}},
    'Hg2Cl2/Hg (3M KCl)': {}, 'HgO/Hg (3M KOH)': {}}


@pytest.fixture
def folders(tmp_path, monkeypatch):
    """A template with one electrode (like a repository file with electrodes added before the
    change) and an empty folder of the program's data; both temporary."""
    template = tmp_path / 'repo' / 'reference_potentials.json'
    template.parent.mkdir()
    template.write_text(json.dumps(ELECTRODE, indent=4), encoding='utf-8')
    data = tmp_path / 'dane'
    monkeypatch.setattr(config, 'TEMPLATE_FILE', template)
    monkeypatch.setenv(config.USER_FOLDER_ENV, str(data))
    config.references.reload()
    yield template, data
    config.references.reload()


def test_tests_never_use_the_users_folder():
    from PyQt5.QtCore import QStandardPaths
    real = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    assert str(config.user_folder()) != real
    assert 'dane_programu' in str(config.user_folder())          # the temporary folder of conftest


def test_first_start_copies_the_template_with_its_electrodes(folders):
    template, data = folders
    before = template.read_bytes()
    manager = config.ReferenceManager()
    assert manager.file_path == data / 'elektrody_odniesienia.json'
    assert manager.file_path.read_bytes() == before              # everything copied, nothing lost
    assert [e.label for e in manager.get_electrode(all=True)] == ['TEST']
    assert template.read_bytes() == before


def test_existing_user_file_is_not_replaced_by_the_template(folders):
    template, data = folders
    data.mkdir()
    own = {'AgCl/Ag (3M KCl)': {}, 'Hg2Cl2/Hg (3M KCl)': {}, 'HgO/Hg (3M KOH)': {}}
    (data / 'elektrody_odniesienia.json').write_text(json.dumps(own), encoding='utf-8')
    manager = config.ReferenceManager()
    assert manager.get_electrode(all=True) is None
    assert json.loads((data / 'elektrody_odniesienia.json').read_text(encoding='utf-8')) == own


def test_save_goes_to_the_user_file_with_a_backup_and_never_to_the_template(folders):
    template, data = folders
    before = template.read_bytes()
    manager = config.references
    electrode = manager.create_electrode('HgO/Hg (3M KOH)', 'NOWA')
    electrode.add_data('2026-12-06 12:00:00', 'OCP2.DTA', 50.0, 0.101, None)
    manager.save()
    path = data / 'elektrody_odniesienia.json'
    saved = json.loads(path.read_text(encoding='utf-8'))
    assert 'NOWA' in saved['HgO/Hg (3M KOH)'] and 'TEST' in saved['AgCl/Ag (3M KCl)']
    assert json.loads((data / 'elektrody_odniesienia.json.bak').read_text(encoding='utf-8')) == ELECTRODE
    assert not list(data.glob('*.tmp'))
    assert template.read_bytes() == before
    # the next start reads the saved electrodes
    config.references.reload()
    labels = sorted(e.label for e in config.references.get_electrode(all=True))
    assert labels == ['NOWA', 'TEST']


def test_damaged_file_falls_back_to_the_backup(folders):
    template, data = folders
    config.references.save()                                     # file + .bak
    config.references.save()
    (data / 'elektrody_odniesienia.json').write_text('{ uszkodzony', encoding='utf-8')
    config.references.reload()
    assert [e.label for e in config.references.get_electrode(all=True)] == ['TEST']


def test_reference_window_saves_to_the_user_file(qapp, folders):
    template, data = folders
    before = template.read_bytes()
    from gui.dialogs.reference_manager import ReferenceManagerWindow
    window = ReferenceManagerWindow()
    config.references.create_electrode('Hg2Cl2/Hg (3M KCl)', 'OKNO').add_data(
        '2026-12-06 13:00:00', 'OCP3.DTA', 10.0, 0.2, None)
    window.accept()                                              # "OK" saves the electrodes
    saved = json.loads((data / 'elektrody_odniesienia.json').read_text(encoding='utf-8'))
    assert 'OKNO' in saved['Hg2Cl2/Hg (3M KCl)']
    assert template.read_bytes() == before


def test_session_copies_are_in_the_same_folder(folders):
    from gui.session_backup import default_folder
    template, data = folders
    assert default_folder() == data / 'sesje'
