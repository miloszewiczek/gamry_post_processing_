from core.experiments.analysis import BaseAnalysis
from typing import List, Callable
import pandas as pd
import numpy as np
from PyQt5.QtWidgets import QInputDialog

class AnalysisManager():
    """
    Aggregator and manager of analyses objects.
    """

    def __init__(self):

        self._analyses: List[BaseAnalysis] = []
        self._on_analysis_added_callbacks: List[Callable[[BaseAnalysis, None]]] = []
        self._on_cleared_callbacks: List[Callable[[], None]] = []
        self.current_analysis_number = 1

    def register_on_added(self, callback: Callable[[BaseAnalysis], None]):
        self._on_analysis_added_callbacks.append(callback)

    def unregister_on_added(self, callback: Callable[[BaseAnalysis], None]):
        if callback in self._on_analysis_added_callbacks:
            self._on_analysis_added_callbacks.remove(callback)

    def register_on_cleared(self, callback: Callable[[], None]):
        self._on_cleared_callbacks.append(callback)

    def clear(self) -> None:
        """Remove every analysis (before a saved state is restored, so nothing is doubled)."""
        self._analyses.clear()
        self.current_analysis_number = 1
        for callback in self._on_cleared_callbacks:
            try:
                callback()
            except Exception as e:
                print(f'Callback failed during clear {e}')

    def add_analysis(self, analysis_obj: BaseAnalysis) -> None:
        """
        Append to analyses container.
        
        Args:
            analysis_obj (BaseAnalysis): Analysis to add.
            
        Returns:
            None
        """

        self._analyses.append(analysis_obj)
        self.current_analysis_number += 1

        # metadata for a later summary of results; analyses from older saved states get it too
        from datetime import datetime
        metadata = analysis_obj.__dict__.setdefault('metadata', {})
        metadata.setdefault('type', type(analysis_obj).__name__)
        metadata.setdefault('created_at', datetime.now().isoformat(timespec='seconds'))

        for callback in self._on_analysis_added_callbacks:
            try:
                callback(analysis_obj)
            except Exception as e:
                print(f'Callback failed during callback {e}')
        
    def get_current_analysis_number(self):
        return self.current_analysis_number
    
    def get_all(self) -> List[BaseAnalysis]: 
        return self._analyses
    
    def delete_analysis(self, analysis_obj: BaseAnalysis) -> BaseAnalysis:
        """
        Delete analysis.

        Args:
            analysis_obj (BaseAnalysis): Analysis to delete.

        Returns:
            deleted_analysis (BaseAnalysis): Deleted analysis. 
        """

        self._analyses.remove(analysis_obj)
        return analysis_obj
    
    def get_analysis_by_name(self, analysis_name:str) -> BaseAnalysis | None:
        """
        Get analysis by name.
        
        Args: 
            analysis_name (str): Name of the analysis to get.
            
        Returns:
            analysis (BaseAnalysis): Analyis of the correct name.
        """
        
        for analysis in self._analyses:
            if getattr(analysis, 'name') == analysis_name:
                return analysis
        else:
            return
        
    def save_iteratively(self):
        from PyQt5.QtWidgets import QFileDialog
        
        file_path, _ = QFileDialog.getSaveFileName(caption = 'Save analyses')
        if file_path:    
            with pd.ExcelWriter(f'{file_path}.xlsx', 'openpyxl', mode = 'w') as writer:
                for analysis in self._analyses:
                    data = analysis.get_data()
                    for sheet_name, data_set in data.items():
                        final_sheet_name = analysis.name + '_' + sheet_name
                        data_set:pd.DataFrame
                        data_set.to_excel(writer, sheet_name = final_sheet_name)

    def ask_for_analysis_name(self, default:str, default_number:int = None):
        
        if default_number is None:
            analysis_number = self.get_current_analysis_number()
        else:
            analysis_number = default_number

        analysis_string = f"{default} {analysis_number}" 
        text, ok = QInputDialog.getText(None, 'Nazwa analizy', 'Nazwa analizy:', text = analysis_string)
        if text and ok:
            return text
        else:
            return    
    
    def __iter__(self):
        return iter(self._analyses)
    
    def __repr__(self):
        return f'AnalysisManager. Current analyses amount: {len(self._analyses)}'


    def get_analysis_to_hd5(self):
        analyses_to_save = self.get_all()
        hd5_dict = {}
        for analysis in analyses_to_save:
            for name, analysis_df in analysis.get_data().items():
                    key = f"/analyses/{analysis.name}/{name}"
                    hd5_dict[key] = analysis_df

        return hd5_dict
    
    def get_analyses(self):
        return self._analyses

    def restore_analyses(self, analyses_list):
        for analysis in analyses_list:
            self.add_analysis(analysis)

analysis_manager = AnalysisManager()

