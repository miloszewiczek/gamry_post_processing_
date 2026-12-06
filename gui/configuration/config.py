"""
Settings of the program kept in JSON files.

- settings.json (in this folder, in the repository): electrode areas and potentials of the
  standard reference electrodes. The program only reads it.
- Reference electrodes and their calibrations: the user's own file
  elektrody_odniesienia.json in the folder of the program's data (the same folder as the
  session copies, e.g. ~/Library/Application Support/MyChemistryLab/ElectrodeAnalyzer/ on
  macOS), not in the repository. reference_potentials.json in this folder is only the
  template: on the first start it is copied to the user's file with all it contains, so
  electrodes added before this change are kept. The program never writes the template.
  A save goes through a temporary file; the previous version is kept as .bak.
"""
import json
import os
import shutil
from pathlib import Path

import pandas as pd
from core.experiments.reference_electrode import ReferenceElectrode

TEMPLATE_FILE = Path(__file__).resolve().parent / 'reference_potentials.json'
USER_FILE_NAME = 'elektrody_odniesienia.json'
# Tests (and scripts) point this at a temporary folder, so they never touch the user's files
USER_FOLDER_ENV = 'GAMRY_PROCESSER_USER_FOLDER'


def user_folder() -> Path:
    """The folder of the program's data (QStandardPaths.AppDataLocation), or USER_FOLDER_ENV."""
    override = os.environ.get(USER_FOLDER_ENV)
    if override:
        return Path(override)
    from PyQt5.QtCore import QStandardPaths
    return Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))


def user_electrodes_file() -> Path:
    return user_folder() / USER_FILE_NAME


def backup_path(path: Path) -> Path:
    return path.with_name(path.name + '.bak')


def ensure_user_electrodes_file() -> Path:
    """The user's file of reference electrodes; on the first start a copy of the template."""
    path = user_electrodes_file()
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        from gui.session_backup import write_atomic
        data = TEMPLATE_FILE.read_bytes() if TEMPLATE_FILE.exists() else b'{}'
        write_atomic(path, data)
    return path


class JsonManager:
    def __init__(self, filename):
        self.file_path = Path(__file__).resolve().parent / filename
        self._settings = {}
        self.load()

    def load(self):
        if self.file_path.exists():
            with open(self.file_path, 'r', encoding='utf-8') as f:
                self._settings = json.load(f)
        else:
            self._settings = {"area": 1}

    def get(self, key, default=None):
        return self._settings.get(key, default)

    def set(self, key, value):
        self._settings[key] = value
        self.save()

    def save(self, object = None):
        with open(self.file_path, 'w', encoding='utf-8') as f:
            json.dump(self._settings, f, indent=4)

db = {}
class ReferenceManager(JsonManager):
    def __init__(self, file_path: Path | None = None):
        # the user's file (see the top of this module), not the template in the repository
        self.file_path = Path(file_path) if file_path else ensure_user_electrodes_file()
        self._settings = {}
        self.load()

        self.electrodes = {}
        self.isEmpty = True
        self.construct_from_json()

    def load(self):
        """The user's file; if it cannot be read (e.g. damaged), the previous version (.bak)."""
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                self._settings = json.load(f)
        except (OSError, ValueError) as error:
            backup = backup_path(self.file_path)
            if not backup.exists():
                raise
            print(f'Nie udało się wczytać {self.file_path} ({error}); wczytano kopię {backup.name}.')
            with open(backup, 'r', encoding='utf-8') as f:
                self._settings = json.load(f)

    def get_electrode(self, label = None, electrode_type = None, all = False, group = False) -> list[ReferenceElectrode] | dict[str:ReferenceElectrode]:
        """Function to retrieve ReferenceElectrode objects based on query. You can search electrdoes
        by label (e.g AM), electrode_type (e.g. AgCl/Ag) or get all of them (all = True) either grouped
        (group = True) or a flat list of all electrodes (group = False)"""
        
        electrodes_to_get = []
        if label:
            for electrode_type_in_dict, electrodes in self.electrodes.items():
                if label in electrodes.keys():
                    electrodes_to_get.append(electrodes[label])
        if electrode_type:
            electrodes_to_get = list(self.electrodes[electrode_type].values())

        if all:
            for electrode_type_in_dict, electrodes in self.electrodes.items():
                if electrodes:

                    # returning e.g. {'AgCl/Ag': [list_of_electrodes]}
                    if group is True:
                        electrodes_to_get = {electrode_key: list(electrodes.values()) for electrode_key, electrodes in self.electrodes.items() if electrodes}
                    
                    # returns a flat list of all electrodes
                    elif group is False:
                        electrodes_to_get = [electrode for electrodes in self.electrodes.values() for electrode in electrodes.values() if electrodes]

        if electrodes_to_get:                
            return electrodes_to_get

    def construct_from_json(self):

        for electrode_type, electrodes in self._settings.items():
            category = self.electrodes.setdefault(electrode_type, {})

            for electrode_label, electrode_measurements in electrodes.items():
                if electrode_measurements:
                    electrode = ReferenceElectrode(electrode_type, electrode_label, electrode_measurements)
                    category[electrode_label] = electrode

        self.isEmpty = False

    def get_electrodes_data(self, electrodes: list[ReferenceElectrode]) -> pd.DataFrame:
        if electrodes:
            result = map(ReferenceElectrode.get_calibration_data, electrodes)
            return pd.concat(result, axis = 1)
    
    def create_electrode(self, electrode_type, label):
        
        new_electrode =ReferenceElectrode(type = electrode_type, label = label, dictionary = None)
        self.electrodes[electrode_type].setdefault(label, new_electrode)
        return new_electrode
    
    def save(self):
        """
        Save the electrodes to the user's file (self.file_path): through a temporary file, the
        previous version kept as .bak. The template in the repository is never written."""
        
        electrode_dict = {
            electrode_type: {
                    electrode_label: electrode.get_dict()
            for electrode_label, electrode in electrodes.items()
            } 
        for electrode_type, electrodes in self.electrodes.items()
}
        from gui.session_backup import write_atomic
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if self.file_path.exists():
            shutil.copy2(self.file_path, backup_path(self.file_path))
        write_atomic(self.file_path, json.dumps(electrode_dict, indent=4, ensure_ascii=False).encode('utf-8'))
        return


class _References:
    """
    The reference electrodes of the program (one ReferenceManager), read at the first use:
    the folder of the program's data is known only once the application has its name.
    """
    _manager = None

    def get(self) -> ReferenceManager:
        if _References._manager is None:
            _References._manager = ReferenceManager()
        return _References._manager

    def reload(self):
        """Read the file again at the next use (tests, another folder)."""
        _References._manager = None

    def __getattr__(self, name):
        return getattr(self.get(), name)


# Tworzysz gotowe instancje raz, w jednym miejscu
defaults = JsonManager("settings.json")
references = _References()
icon_path = 'Fugue_icons/fugue-icons-3.5.6/icons/'