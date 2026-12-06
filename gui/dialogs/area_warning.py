"""Yellow bar in analysis windows: the electrode area of some measurements is not set."""
from PyQt5.QtWidgets import QLabel

DEFAULT_AREA = 1      # the area every measurement has until it is set


def experiments_without_area(sample_dict: dict) -> list:
    """Measurements of {sample: [experiments]} whose geometrical area is still the default 1 cm²."""
    return [exp for experiments in sample_dict.values() for exp in experiments
            if getattr(exp, 'geometrical_area', DEFAULT_AREA) == DEFAULT_AREA]


def area_warning_text(missing: list, total: int, max_listed: int = 5) -> str:
    if not missing:
        return ''
    names = ', '.join(str(e.file_name) for e in missing[:max_listed])
    if len(missing) > max_listed:
        names += f' i {len(missing) - max_listed} więcej'
    return (f'Powierzchnia elektrody nie jest ustawiona dla pomiarów: {len(missing)} z {total} ({names}). '
            f'Program przyjmuje wtedy 1 cm², więc „gęstość prądu” tych pomiarów to w rzeczywistości prąd '
            f'(A/cm² = A, mA/cm² = mA), a wyniki „na cm²” nie są przeliczone na powierzchnię. '
            f'Ustaw ją w menu Parametry → Parametry pomiaru… i otwórz to okno ponownie.')


class AreaWarning(QLabel):
    """Shown only when some of the measurements have no area set. Changes no calculation."""

    def __init__(self, sample_dict: dict, parent=None):
        super().__init__(parent)
        self.setWordWrap(True)
        self.setStyleSheet('background: #fff3b0; color: #4a3b00; border: 1px solid #e0c200;'
                           'border-radius: 3px; padding: 4px;')
        total = sum(len(v) for v in sample_dict.values())
        self.missing = experiments_without_area(sample_dict)
        self.setText(area_warning_text(self.missing, total))
        self.setVisible(bool(self.missing))
