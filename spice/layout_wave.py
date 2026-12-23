"""Validate layout transients and measure their actual sample times."""

import re
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from run_sky130 import INIT, TECH, execute

LIB = TECH / "ngspice/sky130.lib.spice"
Trace = NDArray[np.float64]


def record(folder: Path) -> Path:
    (folder / ".spiceinit").write_text(INIT)
    log = execute(folder)
    path = folder / "wave.dat"
    counts = re.findall(r"No\. of Data Rows\s*:\s*(\d+)", log)
    with path.open() as f:
        if not counts or int(counts[-1]) != sum(1 for _ in f):
            raise ValueError(f"Incomplete data in {path}")
    return path


def load(path: Path, columns: int, end_ns: float) -> Trace:
    data = np.loadtxt(path, ndmin=2)
    if len(data) < 2 or data.shape[1] != columns or not np.isfinite(data).all():
        raise ValueError("malformed layout recording")
    t = data[:, 0]
    if t[0] > 1e-9 or np.any(np.diff(t) <= 0) or t[-1] < end_ns * 1e-9 - 1e-15:
        raise ValueError("incomplete or unordered recording")
    return data


def fft_freq(t: Trace, y: Trace) -> tuple[float, float]:
    """Dominant frequency (Hz) and phase (radians), from nonuniform time points."""
    # The simulator takes shorter steps near switching. An FFT needs equal steps.
    n = len(t)
    if n < 4:
        raise ValueError("too few measurements")
    grid = np.linspace(t[0], t[-1], n)
    signal = np.interp(grid, t, y)
    bins = np.fft.rfftfreq(n, grid[1] - grid[0])
    spectrum = np.fft.rfft((signal - signal.mean()) * np.hanning(n))
    band = (bins >= 5e6) & (bins <= 200e6)
    if not np.any(band) or np.ptp(signal) == 0:
        return 0.0, 0.0
    index = int(np.argmax(np.where(band, np.abs(spectrum), -1)))
    return float(bins[index]), float(np.angle(spectrum[index]))


def uniform(data: Trace, start_ns: float, end_ns: float) -> Trace:
    """Interpolate all columns on one grid at the requested window endpoints."""
    t = data[:, 0]
    start, end = 1e-9 * start_ns, 1e-9 * end_ns
    n = int(np.count_nonzero((t >= start) & (t <= end)))
    if n < 4 or start < t[0] - 1e-15 or end > t[-1] + 1e-15:
        raise ValueError("incomplete measurement window")
    grid = np.linspace(start, end, n)
    return np.column_stack([grid, *(np.interp(grid, t, v) for v in data[:, 1:].T)])
