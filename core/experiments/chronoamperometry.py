from .base import *

class Chronoamperometry(Experiment):
    def __init__(self, file_path, date_time, id, tag, cycle):
        super().__init__(file_path, date_time, id, tag, cycle)

    def process_data(self):

        return super().process_data()


    def get_multiindex_labels(self, columns, curve_index, add_curve_index = True) -> tuple[list[list[str]], list[str]]:
        """
        Returns levels and names for multiindexing. Is different for each
        type of experiment.
        Returns:
        - list of lists: values for each level of the Multiindex (e.g. [[path], [curve_name], [column1, column2, column2, ...]])
        - list of level names (e.g. ['Path, 'Curve', 'Metric])
        """
        final_potential = self.meta_data['VSTEP2'] + self.reference_potential
        final_potential = '{:.3f}'.format(final_potential)

        level_values = [[self.file_path], [final_potential], columns]
        level_names = ['Path', 'E vs RHE [V]', 'Parameter']
        return level_values, level_names

    def _add_computed_column(self, curve:pd.DataFrame) -> pd.DataFrame:

        curve['J_GEO [A/cm2]'] = curve['Im']/self.geometrical_area
        curve['E vs RHE [V]'] = curve['Vf'] + self.reference_potential
        curve['T [s]'] = curve['T']

        columns = ['T [s]', 'E vs RHE [V]', 'J_GEO [A/cm2]']
        if self.Ru != 0:
            curve['E_iR vs RHE [V]'] = curve['Vf'] + self.reference_potential - self.Ru * curve['Im']
            columns = ['T [s]', 'E vs RHE [V]', 'E_iR vs RHE [V]', 'J_GEO [A/cm2]']

        curve = curve.reset_index(drop=True)

        return curve[columns]

    @property
    def default_x(self) -> str:
        """Dla Chronoamperometrii osią X jest zawsze Czas."""
        return 'T [s]'

    @property
    def default_y(self) -> str:
        """Dla Chronoamperometrii osią Y jest gęstość prądu."""
        return 'J_GEO [A/cm2]'

    @property
    def potential(self) -> float:
        return self.meta_data['VSTEP2'] + self.reference_potential
