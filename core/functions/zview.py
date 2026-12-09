"""
Gamry EIS files (.DTA) to ZView files (.z60).

From the GitHub version (core/functions/utilities.py, convert_to_zview), the same file content:
the ZView header and the columns Freq(Hz), DCcurr(A), DCpot(V), Time(S), Zprime(Ohm), Zbis(Ohm),
GD, X, Y (DC current, DC potential, GD, X and Y written as 0). No windows here: the program asks
where to save (gui/integrations/zview.py).
"""
from pathlib import Path

import gamry_parser
import pandas as pd

HEADER_LINES = [
    'ZView Calculated Data File: Version 1.1',
    'Raw Data',
    'Sweep Frequency: Control Voltage',
    '""', '""', '""', '""', '""',
]


def zview_table(dta_path) -> pd.DataFrame:
    """The ZView table of the first curve of an EIS file. ValueError when it is not an EIS file."""
    parser = gamry_parser.GamryParser()
    try:
        parser.load(str(dta_path))
    except Exception as error:
        raise ValueError(f'nie udało się odczytać pliku ({type(error).__name__}: {error})') from error
    if not parser.curves:
        raise ValueError('plik nie zawiera danych')
    curve = parser.curves[0]
    missing = [c for c in ('Freq', 'Time', 'Zreal', 'Zimag') if c not in curve.columns]
    if missing:
        raise ValueError('to nie jest pomiar EIS (brak kolumn: ' + ', '.join(missing) + ')')
    return pd.DataFrame({
        'Freq(Hz)': curve['Freq'],
        'DCcurr(A)': 0,
        'DCpot(V)': 0,
        'Time(S)': curve['Time'],
        'Zprime(Ohm)': curve['Zreal'],
        'Zbis(Ohm)': curve['Zimag'],
        'GD': 0,
        'X': 0,
        'Y': 0,
    })


def z60_name(dta_path) -> str:
    """File name of the ZView file: the name of the .DTA file with .z60."""
    return Path(dta_path).with_suffix('.z60').name


def write_z60(table: pd.DataFrame, target) -> Path:
    """Write the table with the ZView header; through a temporary file, so a failed write leaves
    an existing file as it was."""
    target = Path(target)
    temporary = target.with_name(target.name + '.tmp')
    with open(temporary, 'w', newline='', encoding='utf-8') as f:
        for line in HEADER_LINES:
            f.write(line + '\n')
        table.to_csv(f, index=False, sep=',', lineterminator='\n')
    temporary.replace(target)
    return target


def convert_to_zview(dta_paths, target_folder) -> tuple[list[Path], dict]:
    """Convert each file into target_folder. Returns (written files, {file: reason it was skipped}).
    A file that cannot be read is skipped (the GitHub version wrote the previous file's data then)."""
    written, skipped = [], {}
    for path in dta_paths:
        try:
            table = zview_table(path)
        except ValueError as error:
            skipped[Path(path)] = str(error)
            continue
        written.append(write_z60(table, Path(target_folder) / z60_name(path)))
    return written, skipped
