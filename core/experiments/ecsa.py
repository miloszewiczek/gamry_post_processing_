from .base import *
from .cyclic_voltammetry import Voltammetry


class ECSA(Voltammetry):
    def __init__(self, file_path, date_time, id, tag, cycle):
        super().__init__(file_path, date_time, id, tag, cycle)

    def calculate_difference_at_potential(self, potential, index = None) -> float:
        '''Current difference Ia - Ic at a given potential: Ia is taken on the anodic branch (potential
        increasing), Ic on the cathodic branch (potential decreasing), each at the point closest to
        the given potential. For a pure double-layer charging current Ia - Ic = 2 * Cdl * v, so the
        slope of (Ia - Ic) vs scan rate equals 2 * Cdl.

        Args:
        self (Voltammetry): meta_data such as potential limits and i-E data
        potential: the potential in V, used to calculate the current difference
        index: curve (cycle) indexes to use; None means all curves

        Returns:
        average_difference: mean of Ia - Ic over the used curves, in A'''

        current_diff_list  = []

        #CHECKS WHETHER THE POTENTIAL LIES WITHIN THE EXPERIMENTAL LIMITS, ADJUSTED BY
        #REFERENCE POTENTIAL OFFSET (works for both orders of VLIMIT1 and VLIMIT2)
        adjusted_limit1 = self.meta_data['VLIMIT1'] + self.reference_potential
        adjusted_limit2 = self.meta_data['VLIMIT2'] + self.reference_potential

        if not (min(adjusted_limit1, adjusted_limit2) <= potential <= max(adjusted_limit1, adjusted_limit2)):
            print('Potential out of range')
            return
        
        if self.isProcessed:
            
            data = self.processed_data
            current_column = 'I [A]'

            if self.Ru > 0:
                potential_column = 'E_iR vs RHE [V]'
            else:
                potential_column = 'E vs RHE [V]'
        else:
            print('Taking Current and Voltage in [A] and [V]. Careful with CDL!!!')
            data = self.data_list
            potential_column = 'Vf'
            current_column = 'Im'
            print('No processed data. Using default Vf and Im columns to calculate the difference!')

        if index is not None:
            data = [data[i] for i in index]

        for curve in data:
            potentials = curve[potential_column].to_numpy()
            currents = curve[current_column].to_numpy()

            anodic, cathodic = self._split_branches(potentials)
            if len(anodic) == 0 or len(cathodic) == 0:
                print('Curve does not contain both an anodic and a cathodic branch')
                continue

            i_anodic = anodic[np.argmin(np.abs(potentials[anodic] - potential))]
            i_cathodic = cathodic[np.argmin(np.abs(potentials[cathodic] - potential))]
            result = currents[i_anodic] - currents[i_cathodic]   # Ia - Ic

            current_diff_list.append(result)

        if not current_diff_list:
            return
        return np.mean(current_diff_list)

    @staticmethod
    def _split_branches(potentials: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        '''Indexes of the anodic (potential increasing) and cathodic (potential decreasing) parts of
        one CV cycle, split at its upper and lower vertex. Works whether the scan starts at a
        vertex or in the middle of the window.'''

        n = len(potentials)
        i_max = int(np.argmax(potentials))
        i_min = int(np.argmin(potentials))

        if i_min < i_max:
            # ... down to the lower vertex, up to the upper vertex, down again
            anodic = np.arange(i_min, i_max + 1)
            cathodic = np.concatenate([np.arange(0, i_min + 1), np.arange(i_max, n)])
        else:
            # ... up to the upper vertex, down to the lower vertex, up again
            cathodic = np.arange(i_max, i_min + 1)
            anodic = np.concatenate([np.arange(0, i_max + 1), np.arange(i_min, n)])
        return anodic, cathodic
    
    def calculate_CDL_integral(self, index = None):
        '''Integral method: area of the CV loop divided by the potential window,
        (closed integral of I dV) / dE = 2 * Cdl * v.
        It has the same meaning as Ia - Ic, so Cdl = slope / 2 of this value vs scan rate.

        Args:
        self (Experiment): Header and numerical data, including scan limits and i-E data
        index: curve (cycle) indexes to use; None means all curves

        Returns:
        mean over the used curves of loop area / potential window, in A
        '''

        capacitance_list = []

        if self.isProcessed:
            data = self.processed_data
            current_column = 'I [A]'
            if self.Ru > 0:
                potential_column = 'E_iR vs RHE [V]'
            else:
                potential_column = 'E vs RHE [V]'
        else:
            data = self.data_list
            potential_column = 'Vf'
            current_column = 'Im'

        if index is not None:
            data = [data[i] for i in index]

        for curve in data:

            potential_data = curve[potential_column].to_numpy()
            current_data = curve[current_column].to_numpy()

            # Area enclosed by the CV loop: signed integral of I dV along the whole scan
            # (forward + backward). A constant background current cancels out, so only
            # the capacitive part remains. Taking abs(I) here would instead return
            # roughly 2x the background current, independent of the scan rate.
            integral_area = abs(np.trapezoid(current_data, potential_data))

            potential_window = abs(self.meta_data['VLIMIT1'] - self.meta_data['VLIMIT2'])
            capacitance_times_scanrate = integral_area/(potential_window)
            capacitance_list.append(capacitance_times_scanrate)

        return np.mean(capacitance_list)
    
    def process_data(self):

        self.processed_data  = super().process_data()
        return self.processed_data
    
