"""
What a plotted column is (quantity, unit) and how to show it on an axis.

The axis title is built from the column that is really drawn, not from the measurement type.
Currents and current densities are shown in A, mA, µA or nA chosen from the data, so the axis
never needs a hidden multiplier such as "1e-6". Only the drawing is scaled: the data of the
measurements stay in A.
"""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Quantity:
    key: str            # curves can share an axis only when their keys are equal
    symbol: str         # matplotlib text, e.g. 'j$_{GEO}$'
    plain: str          # the same in plain text, for messages, e.g. 'j_GEO'
    unit: str           # base unit of the column: 'A', 'A/cm²', 'V', 's', 'Ω'
    scalable: bool = False   # True for currents: shown in A, mA, µA or nA
    ir_corrected: bool = False

    def label(self, unit: str | None = None) -> str:
        return f'{self.symbol} [{unit or self.unit}]'

    def plain_label(self) -> str:
        return f'{self.plain} [{self.unit}]'


def _potential(exp, corrected: bool) -> Quantity:
    # Without a reference potential the column holds the potential vs the reference electrode,
    # even though its name says "vs RHE"
    reference = 'RHE' if getattr(exp, 'reference_potential', 0) else 'odn.'
    symbol = 'E$_{iR}$' if corrected else 'E'
    plain = 'E_iR' if corrected else 'E'
    return Quantity(key=f'E vs {reference}', symbol=f'{symbol} vs {reference}', plain=f'{plain} vs {reference}',
                    unit='V', ir_corrected=corrected)


_FIXED = {
    'I [A]': Quantity('I', 'I', 'I', 'A', scalable=True),
    'J_GEO [A/cm2]': Quantity('j_GEO', 'j$_{GEO}$', 'j_GEO', 'A/cm²', scalable=True),
    'J_ECSA [A/cm2]': Quantity('j_ECSA', 'j$_{ECSA}$', 'j_ECSA', 'A/cm²', scalable=True),
    'T [s]': Quantity('t', 't', 't', 's'),
    'log10 J_GEO [A/cm2]': Quantity('log j_GEO', 'log$_{10}$|j$_{GEO}$|', 'log10|j_GEO|', 'A/cm²'),
    'Zreal [Ohm]': Quantity("Z'", "Z′", "Z′", 'Ω'),
    '-Zimag [Ohm]': Quantity('-Z"', "−Z″", "−Z″", 'Ω'),
}


def quantity_of(column: str, exp=None) -> Quantity:
    """The quantity stored in a processed-data column of the given measurement."""
    if column == 'E vs RHE [V]':
        return _potential(exp, corrected=False)
    if column == 'E_iR vs RHE [V]':
        return _potential(exp, corrected=True)
    if column in _FIXED:
        return _FIXED[column]
    # Unknown column: its own name, never shared with a different column
    return Quantity(column, column, column, '')


PREFIXES = ((1.0, ''), (1e-3, 'm'), (1e-6, 'µ'), (1e-9, 'n'))


def choose_scale(values, quantity: Quantity) -> tuple[float, str]:
    """
    (factor, unit) for drawing: values * factor are shown in unit. For currents the prefix is
    chosen so that the largest value is at least 1 (e.g. 0.0175 A → 17.5 mA, 6e-6 A → 6 µA).
    """
    if not quantity.scalable:
        return 1.0, quantity.unit
    finite = np.abs(np.asarray(values, dtype=float))
    finite = finite[np.isfinite(finite)]
    largest = finite.max() if finite.size else 0.0
    if largest == 0:
        return 1.0, quantity.unit
    for size, prefix in PREFIXES:
        if largest >= size:
            return 1.0 / size, prefix + quantity.unit
    return 1.0 / PREFIXES[-1][0], PREFIXES[-1][1] + quantity.unit


def tick_text(value: float, factor: float = 1.0) -> str:
    """A tick number shown in the scaled unit: no rounding noise, no '-0', a real minus sign."""
    shown = round(value * factor, 9)
    text = f'{shown:.6g}'
    if text in ('-0', '0'):
        return '0'
    return text.replace('-', '−')


def show_in_units(ax, quantity: Quantity, values, axis: str = 'y') -> tuple[float, str]:
    """
    Show an axis in a readable unit (A, mA, µA, nA) instead of a "1e-6" multiplier. Only the
    numbers on the axis are scaled; the drawn data stay in the base unit, so lines, cursors and
    clicks keep their values.
    """
    from matplotlib.ticker import FuncFormatter
    factor, unit = choose_scale(values, quantity)
    target = ax.yaxis if axis == 'y' else ax.xaxis
    target.set_major_formatter(FuncFormatter(lambda v, _pos, f=factor: tick_text(v, f)))
    target.set_label_text(quantity.label(unit))
    return factor, unit


def with_prefix(value: float, unit: str, digits: int = 3) -> str:
    """A single result with a readable prefix, e.g. 3.51e-6 F → '3.51 µF'."""
    if value is None or not np.isfinite(value):
        return f'– {unit}'
    for size, prefix in PREFIXES:
        if abs(value) >= size:
            break
    if value == 0:
        size, prefix = 1.0, ''
    return f'{value / size:.{digits}g} {prefix}{unit}'.replace('-', '−')


# Quantity of the CDL fit plot: the current difference Ia − Ic, stored in A
DELTA_I = Quantity('ΔI', r'$\Delta I = I_a - I_c$', 'ΔI = Ia − Ic', 'A', scalable=True)

# Lower Tafel plot: the local slope of E vs log10|j|
TAFEL_DERIVATIVE = Quantity('dE/dlog j', 'dE/dlog$_{10}$|j|', 'dE/dlog10|j|', 'V/dec')


def editable_label(quantity: Quantity, unit: str | None = None) -> str:
    """
    The axis title written the way the Mini Origin fields take it: 'j_{GEO} [A/cm²]' instead of
    the matplotlib text 'j$_{GEO}$ [A/cm²]' (Mini Origin turns _{...} into a subscript itself).
    """
    import re
    text = quantity.label(unit)
    text = re.sub(r'\$_\{([^}]*)\}\$', r'_{\1}', text)
    text = re.sub(r'\$\^\{([^}]*)\}\$', r'^{\1}', text)
    return text


def robust_limits(values, cap: float | None = None, whisker: float = 1.5):
    """
    Axis limits for noisy data: the middle half of the values with a margin (as in a box plot),
    so single spikes do not flatten the rest. With cap, never wider than (-cap, cap).
    None when there are no finite values.
    """
    finite = np.asarray(values, dtype=float)
    finite = finite[np.isfinite(finite)]
    if finite.size == 0:
        return None
    q1, q3 = np.percentile(finite, [25, 75])
    spread = q3 - q1 if q3 > q1 else max(abs(q1), 1e-12)
    low, high = q1 - whisker * spread, q3 + whisker * spread
    if cap is not None:
        low, high = max(low, -cap), min(high, cap)
    return low, high
