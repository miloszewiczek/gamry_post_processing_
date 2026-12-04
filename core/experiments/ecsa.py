from .base import *
from .cyclic_voltammetry import Voltammetry


class ECSA(Voltammetry):
    def __init__(self, file_path, date_time, id, tag, cycle):
        super().__init__(file_path, date_time, id, tag, cycle)

    def calculate_difference_at_potential(self, potential, index = None) -> float:
        '''A method to calculate the difference of current at a specific potential. The potential must lie
        between the potential limits from the experiment. This function needs to be combined with linear_regression
        method to calculate the double-layer capacitance.
        
        Args:
        self (Voltammetry): meta_data such as potential limits and i-E data
        potential: the potential in V, used to calculate the current difference
        
        Returns:
        average_difference: an average of all measurements within an experiment'''

        current_diff_list  = []

        #CHECKS WHETHER THE POTENTIAL LIES WITHIN THE EXPERIMENTAL LIMITS, ADJUSTED BY 
        #REFERENCE POTENTIAL OFFSET
        adjusted_limit1 = self.meta_data['VLIMIT1'] + self.reference_potential
        adjusted_limit2 = self.meta_data['VLIMIT2'] + self.reference_potential

        if adjusted_limit1 > adjusted_limit2:
            if (potential > adjusted_limit1) or (potential < adjusted_limit2):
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
            distances = (curve[potential_column] - potential).abs()
            minimal_distance_index = distances.argsort()[:2]
            current_values = curve.iloc[minimal_distance_index][current_column]
            result = abs(current_values.iloc[0] - current_values.iloc[1])
            
            current_diff_list.append(result)

        return np.mean(current_diff_list)
    
    def calculate_CDL_integral(self, index = None):
        '''A method to calculate the double-layer capacitance using the integral method:
        C_DL = integral(idv)/(2 * scanrate * potential window)
        
        Args:
        self (Experiment): Header and numerical data, including scan limits and i-E data
        
        Returns:
        average_capacitance: average value of all curves in the experiment, in Farads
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
    
    def get_parameter_dict(self):

        results_dict = {'id': self.id, 'integral': self.integral, 'diff': (self.diff)}
        #return {'Difference(s)': self.diff, 'Integral': self.integral}
        return results_dict
    
