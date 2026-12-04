from .base import *

class LinearVoltammetry(Experiment):
    def __init__(self, file_path, date_time, id, tag, cycle):
        super().__init__(file_path, date_time, id, tag, cycle)
        self.tafel_curves = []

    def process_data(self) -> pd.DataFrame:

        # One Tafel curve per processed curve, rebuilt on every processing
        self.tafel_curves = []
        result = super().process_data()

        return result

    def _add_computed_column(self, curve):
        LSV_curve =  super()._add_computed_column(curve)
        current_density = LSV_curve['J_GEO [A/cm2]']

        # Tafel plot uses log10|J| of the dominant polarity of the scan: negative (cathodic, e.g. HER)
        # or positive (anodic, e.g. OER). Points of the opposite sign (around the onset) become NaN,
        # so they cannot enter the fitted range.
        largest = current_density.abs().idxmax() if current_density.notna().any() else None
        polarity = -1.0 if largest is None or current_density[largest] < 0 else 1.0
        with np.errstate(divide='ignore', invalid='ignore'):
            log_current_density = np.log10(polarity * current_density)
        log_current_density = log_current_density.where(np.isfinite(log_current_density))
        log_current_density.name = 'log10 J_GEO [A/cm2]'

        if self.Ru != 0:
            columns = 'E_iR vs RHE [V]'
        else:
            columns = 'E vs RHE [V]'
        Tafel_curve = pd.concat([log_current_density, LSV_curve[columns]], axis=1)
        self.tafel_curves.append(Tafel_curve)

        return LSV_curve

    def get_multiindex_labels(self, columns, curve_index, add_curve_index=True):

        level_values = [[f'{self.file_path}'], columns]
        level_names = ['Path', 'Parameter']
        return level_values, level_names

    @property
    def tafel_x(self):
        if self.tafel_curves:
            return 'log10 J_GEO [A/cm2]'

    @property
    def tafel_y(self):
        if self.Ru != 0 and self.tafel_curves:
            return 'E_iR vs RHE [V]'
        elif self.Ru == 0 and self.tafel_curves:
            return 'E vs RHE [V]'


    def get_xy_tafel_data(self, curve_index: int) -> tuple[pd.Series, pd.Series]:
        if not self.isProcessed:
            raise RuntimeError("Dane nie zostały jeszcze przeliczone. Wywołaj process_data().")

        df = self.tafel_curves[curve_index]
        return df[self.tafel_x], df[self.tafel_y]
