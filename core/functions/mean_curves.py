"""
Mean of several measured curves (e.g. repeated LSV, CV or chronoamperometry runs).

Curves are not averaged point by point (row index), because their X values (potential, time)
generally differ. Instead:

1. every curve is split into branches in which X changes in one direction
   (a CV gives an anodic and a cathodic branch, an LSV or a chronoamperometry one branch);
2. branches are matched by their order and direction;
3. for every branch only the X range covered by all curves is used (no extrapolation);
4. all curves are linearly interpolated onto a common, evenly spaced X grid;
5. mean, standard deviation and number of curves are computed on that grid.

With a single curve the standard deviation is undefined and is reported as NaN, not 0.
"""

import numpy as np
import pandas as pd


def split_monotonic_branches(x, y, tolerance: float = None) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """
    Split a curve into branches in which x increases ('up') or decreases ('down').

    A change of direction is accepted only when x moves back from the extreme reached so far by
    more than `tolerance`, so measurement noise does not create spurious branches. By default the
    tolerance is 2 % of the total x span. Every point belongs to exactly one branch: the vertex
    point ends the branch leading to it, the next branch starts right after it. (Sharing the vertex
    would mix the current of both branches into the first grid point of the second branch.)

    Returns:
        list of (direction, x, y) for branches with at least two points.
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    valid = np.isfinite(x) & np.isfinite(y)
    x, y = x[valid], y[valid]
    n = len(x)
    if n < 2:
        return []

    span = np.max(x) - np.min(x)
    if span == 0:
        return []
    if tolerance is None:
        tolerance = 0.02 * span

    branches = []
    start = 0
    direction = None          # 'up' / 'down', unknown until x has moved by more than tolerance
    extreme = 0               # index of the furthest point in the current direction

    for i in range(1, n):
        if direction is None:
            if x[i] - x[start] > tolerance:
                direction = 'up'
            elif x[start] - x[i] > tolerance:
                direction = 'down'
            extreme = i if direction is not None else extreme
            continue

        if direction == 'up':
            if x[i] >= x[extreme]:
                extreme = i
            elif x[extreme] - x[i] > tolerance:
                branches.append(('up', start, extreme))
                start, direction = extreme + 1, 'down'
                extreme = i
        else:
            if x[i] <= x[extreme]:
                extreme = i
            elif x[i] - x[extreme] > tolerance:
                branches.append(('down', start, extreme))
                start, direction = extreme + 1, 'up'
                extreme = i

    if direction is not None:
        branches.append((direction, start, n - 1))

    result = []
    for direction, i0, i1 in branches:
        if i1 - i0 + 1 >= 2:
            result.append((direction, x[i0:i1 + 1], y[i0:i1 + 1]))
    return result


def _median_step(x: np.ndarray) -> float:
    steps = np.abs(np.diff(x))
    steps = steps[steps > 0]
    return float(np.median(steps)) if len(steps) else 0.0


def mean_curves(curves: list[tuple], names: list[str], x_name: str = 'X', y_name: str = 'Y'):
    """
    Mean curve of several curves on a common grid, branch by branch.

    Args:
        curves: list of (x, y) array-likes, one per measured curve.
        names: a label for every curve (used as column names of the interpolated table).
        x_name, y_name: names of the x and y quantities (used in column names).

    Returns:
        summary (DataFrame): Branch, Direction, x, Mean y, Std y, N
        interpolated (DataFrame): Branch, Direction, x and one interpolated y column per curve
        notes (list[str]): branches that were skipped and why

    Raises:
        ValueError: if the curves do not have the same sequence of branches.
    """
    if len(curves) != len(names):
        raise ValueError('Każda krzywa musi mieć nazwę.')
    if not curves:
        raise ValueError('Brak krzywych do uśrednienia.')
    if len(set(names)) != len(names):
        raise ValueError('Nazwy krzywych muszą być unikalne.')

    split = [split_monotonic_branches(x, y) for x, y in curves]
    patterns = [[direction for direction, _, _ in branches] for branches in split]
    if any(not p for p in patterns):
        empty = [name for name, p in zip(names, patterns) if not p]
        raise ValueError('Te krzywe nie mają użytecznych danych (mniej niż dwie różne wartości x): ' + ', '.join(empty))
    if any(p != patterns[0] for p in patterns):
        described = '\n'.join(f'{name}: {" -> ".join(p)}' for name, p in zip(names, patterns))
        raise ValueError('Krzywe nie mają tych samych gałęzi (kierunku zmian x), '
                         'więc nie da się ich uśrednić gałąź po gałęzi:\n' + described)

    summary_parts, interpolated_parts, notes = [], [], []
    for k, direction in enumerate(patterns[0]):
        branch_label = k + 1
        xs = [split[c][k][1] for c in range(len(curves))]
        ys = [split[c][k][2] for c in range(len(curves))]

        low = max(np.min(x) for x in xs)
        high = min(np.max(x) for x in xs)
        if not high > low:
            notes.append(f'Gałąź {branch_label} ({direction}): krzywe nie mają wspólnego zakresu {x_name}; pominięto.')
            continue

        # The coarsest sampling among the curves, so the grid does not pretend a finer resolution
        step = max(_median_step(x) for x in xs)
        if step <= 0:
            notes.append(f'Gałąź {branch_label} ({direction}): nie da się ustalić kroku x; pominięto.')
            continue
        n_points = int(np.floor((high - low) / step + 1e-9)) + 1
        if n_points < 2:
            notes.append(f'Gałąź {branch_label} ({direction}): wspólny zakres {x_name} jest krótszy niż jeden krok; pominięto.')
            continue
        grid = low + step * np.arange(n_points)          # all points lie within [low, high]
        if direction == 'down':
            grid = grid[::-1]                             # keep the order of the scan

        columns = {}
        for name, x, y in zip(names, xs, ys):
            order = np.argsort(x, kind='stable')          # np.interp needs increasing x
            columns[name] = np.interp(grid, x[order], y[order])
        values = np.column_stack(list(columns.values()))

        n_curves = values.shape[1]
        mean = values.mean(axis=1)
        std = values.std(axis=1, ddof=1) if n_curves > 1 else np.full(len(grid), np.nan)

        summary_parts.append(pd.DataFrame({
            'Branch': branch_label,
            'Direction': direction,
            x_name: grid,
            f'Mean {y_name}': mean,
            f'Std {y_name}': std,
            'N': n_curves,
        }))
        interpolated = pd.DataFrame({'Branch': branch_label, 'Direction': direction, x_name: grid})
        for name, column in columns.items():
            interpolated[name] = column
        interpolated_parts.append(interpolated)

    if not summary_parts:
        raise ValueError('Nie ma czego uśrednić:\n' + '\n'.join(notes))

    summary = pd.concat(summary_parts, ignore_index=True)
    interpolated = pd.concat(interpolated_parts, ignore_index=True)
    return summary, interpolated, notes
