"""Warning for potential setpoints defined vs Eoc (flag T); the data must stay unchanged."""
import re
from pathlib import Path

import pytest

from conftest import INPUT, input_files
from core import ExperimentLoader

EOC_TITLE = 'Nastawy potencjału względem Eoc'


def copy_with_t_flags(source: Path, names: list[str], target_dir: Path) -> Path:
    """Copy of a .DTA file with the given setpoints switched from F to T (data tables untouched)."""
    text = source.read_text(encoding='cp1252', errors='replace')
    for name in names:
        text, count = re.subn(rf'^({name}\tPOTEN\t[^\t]*\t)F\t', r'\1T\t', text, flags=re.M)
        assert count == 1, (source.name, name)
    target = target_dir / f'EOC_{source.name}'
    target.write_text(text, encoding='cp1252')
    return target


@pytest.fixture
def flagged_copies(tmp_path):
    cv = copy_with_t_flags(INPUT / 'CV_ECSA_#1_#1.DTA', ['VLIMIT1', 'VLIMIT2'], tmp_path)
    chrono = copy_with_t_flags(INPUT / 'CHRONOPOINTS_#1_#1.DTA', ['VSTEP2'], tmp_path)
    return cv, chrono


def test_t_flags_are_detected(flagged_copies):
    cv, chrono = flagged_copies
    loader = ExperimentLoader()
    assert loader.create_experiment(str(cv)).setpoints_vs_eoc == ['VLIMIT1', 'VLIMIT2']
    assert loader.create_experiment(str(chrono)).setpoints_vs_eoc == ['VSTEP2']


def test_sample_files_have_no_t_flags():
    loader = ExperimentLoader()
    flagged = [f.name for f in input_files('*.DTA') if loader.create_experiment(str(f)).setpoints_vs_eoc]
    assert flagged == []


def test_warning_only_for_flagged_files(main_window, messages, flagged_copies):
    panel = main_window.experiment_panel
    panel.load_data(input_files('*.DTA'))
    assert not [m for m in messages if m[1] == EOC_TITLE]

    messages.clear()
    cv, chrono = flagged_copies
    panel.load_data([cv, chrono, INPUT / 'CV_ECSA_#1_#1.DTA'])
    warnings = [text for kind, title, text in messages if title == EOC_TITLE]
    assert len(warnings) == 1
    assert 'EOC_CV_ECSA_#1_#1.DTA: VLIMIT1, VLIMIT2' in warnings[0]
    assert 'EOC_CHRONOPOINTS_#1_#1.DTA: VSTEP2' in warnings[0]
    assert '• CV_ECSA_#1_#1.DTA' not in warnings[0]          # the unflagged original is not listed


@pytest.mark.parametrize('name, keys', [('CV_ECSA_#1_#1.DTA', ('VLIMIT1', 'VLIMIT2')),
                                        ('CHRONOPOINTS_#1_#1.DTA', ('VSTEP2',))])
def test_data_unchanged_by_flag(flagged_copies, name, keys):
    copy = next(c for c in flagged_copies if c.name == f'EOC_{name}')

    def processed(path):
        e = ExperimentLoader().create_experiment(str(path))
        e.load_all()
        e.process_data()
        return e

    original, flagged = processed(INPUT / name), processed(copy)
    assert len(original.processed_data) == len(flagged.processed_data)
    assert all(a.equals(b) for a, b in zip(original.processed_data, flagged.processed_data))
    assert all(original.meta_data[k] == flagged.meta_data[k] for k in keys)
