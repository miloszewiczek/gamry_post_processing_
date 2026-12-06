import pandas as pd
import numpy as np
from typing import List, Literal, Union, Dict, Any
import pandas as pd
from PyQt5.QtWidgets import QInputDialog

class BaseAnalysis():
    # Set for every analysis when it is added to the AnalysisManager (see describe_sources):
    #   type, created_at, parameters (window settings), sources (measured files).
    # Kept apart from data, so the exported tables do not change; analyses restored from older
    # saved states have no such attribute (read it with getattr(analysis, 'metadata', {})).
    metadata: dict

    def __init__(self, data: dict, name = None, metadata: dict = None, **kwargs):

        self.metadata = dict(metadata or {})
        self.name = name
        if not isinstance(data, dict):
            self.data = {'Data 1': data}
        else:
            self.data = data
        self.dictionary = {}

        if name is None:
            self.name, ok = QInputDialog.getText(None, 'Input Name', 'Please input the name of the analysis')
            if not ok:
                return
        
        for karg in kwargs:
            self.dictionary[karg] = kwargs[karg]

    def get_dictionary(self) -> dict:
        return self.dictionary
    
    def get_data(self) -> dict:
        return self.data
    
    def __repr__(self):
        return f'Analysis name: {self.name}'


def describe_sources(experiments) -> list[dict]:
    """The measured files of an analysis, for its metadata: path, name, ID and folder (sample)."""
    sources = []
    for experiment in experiments:
        sources.append({'file': str(getattr(experiment, 'file_path', '')),
                        'name': getattr(experiment, 'file_name', ''),
                        'id': getattr(experiment, 'id', None),
                        'sample': str(getattr(experiment, 'folder', ''))})
    return sources


# Definiujemy unikalny typ dla poziomów Twojego MultiIndexu


class OverpotentialAnalysis(BaseAnalysis):
    def __init__(self, name:dict, data:dict, **kwargs):
        super().__init__(name = name, data = data, **kwargs)

    
class DoubleLayerAnalysis(BaseAnalysis):
    def __init__(self, name:dict, data:dict, **kwargs):
        super().__init__(name = name, data = data, **kwargs)
        

class ChronopointAnalysis(BaseAnalysis):
    def __init__(self, name:dict, data:dict, **kwargs):
        super().__init__(name = name, data = data, **kwargs)
        

class TafelAnalysis(BaseAnalysis):
    def __init__(self, name:dict, data:dict, **kwargs):
        super().__init__(name = name, data = data, **kwargs)
        

class MeanAnalysis(BaseAnalysis):
    def __init__(self, name:dict, data:dict, **kwargs):
        super().__init__(name = name, data = data, **kwargs)
        
    


