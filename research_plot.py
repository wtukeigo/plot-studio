"""Local research styles, raw weighted histograms, and PDF/PNG export.

No normalization, confidence intervals, ROC computation, or automatic visual QA.
Requires NumPy and Matplotlib.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import json
import platform
import tempfile

import matplotlib as mpl
from cycler import cycler
import numpy as np


COLORS = ("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000")
LINESTYLES = ("-", "--", "-.", ":", "--", "-.", "-")
MARKERS = ("o", "s", "^", "D", "v", "P", "X")
PRESETS = {
    "paper": {"size": (3.5, 2.6), "font": 9, "line": 1.4},
    "slides": {"size": (8.0, 4.5), "font": 18, "line": 2.2},
    "diagnostic": {"size": (6.4, 4.2), "font": 11, "line": 1.5},
}


_active = ContextVar("research_plot_active", default=False)
PAPER_COLORS = ("#222222", "#244F78", "#953F29", "#226458", "#694678", "#825900", "#546470")
for name in ("paper-hep", "paper-modern", "paper-mono", "collaboration"):
    PRESETS[name] = dict(PRESETS["paper"], line=1.15)


def series_style(index, *, markers=None):
    """Return a stable style; require a deliberate choice beyond seven series."""
    if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(COLORS):
        raise ValueError("series index must be an integer from 0 to 6")
    cycle = list(mpl.rcParams["axes.prop_cycle"])
    if _active.get():
        if index >= len(cycle):
            raise ValueError("series exceeds configured cycle")
        result = cycle[index].copy()
    else:
        result = {"color": COLORS[index], "linestyle": LINESTYLES[index]}
    if markers is False:
        result.pop("marker", None)
    if markers:
        result["marker"] = MARKERS[index]
    return result


@contextmanager
def plot_style(preset="diagnostic", *, overrides=None):
    """Apply a preset locally; create the figure inside this context."""
    if preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose {tuple(PRESETS)}")
    p = PRESETS[preset]
    rc = {
        "figure.figsize": p["size"], "figure.dpi": 120,
        "figure.constrained_layout.use": True,
        "font.family": "DejaVu Sans", "font.size": p["font"],
        "axes.labelsize": p["font"], "axes.titlesize": p["font"],
        "xtick.labelsize": p["font"], "ytick.labelsize": p["font"],
        "legend.fontsize": p["font"] * 0.9, "legend.frameon": False,
        "axes.prop_cycle": cycler(color=COLORS) + cycler(linestyle=LINESTYLES),
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.axisbelow": True, "axes.linewidth": 0.8,
        "axes.grid": preset == "diagnostic", "grid.alpha": 0.2,
        "lines.linewidth": p["line"], "lines.markersize": 4 if preset.startswith("paper") else 6,
        "xtick.direction": "in", "ytick.direction": "in",
        "figure.facecolor": "white", "axes.facecolor": "white",
        "savefig.facecolor": "white", "savefig.transparent": False,
        "savefig.dpi": 300, "savefig.bbox": None,
        "text.usetex": False, "pdf.fonttype": 42, "ps.fonttype": 42,
        "image.cmap": "cividis",
    }
    if preset == "collaboration" and not overrides:
        raise ValueError("collaboration requires project rc overrides")
    if preset.startswith("paper-") or preset == "collaboration":
        mono = preset == "paper-mono"
        cycle = cycler(color=("#111111",) * 7 if mono else PAPER_COLORS) + cycler(linestyle=LINESTYLES)
        if mono:
            cycle += cycler(marker=MARKERS)
            rc.update({"image.cmap": "Greys"})
        rc["axes.prop_cycle"] = cycle
        if preset in ("paper-hep", "paper-mono"):
            rc.update({"font.family": "STIXGeneral", "mathtext.fontset": "stix",
                       "axes.spines.top": True, "axes.spines.right": True,
                       "xtick.top": True, "ytick.right": True, "axes.linewidth": 0.65})
        elif preset == "paper-modern":
            rc.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
                       "mathtext.fontset": "dejavusans"})
    rc.update(overrides or {})
    with mpl.rc_context(rc):
        token = _active.set(True)
        try:
            yield
        finally:
            _active.reset(token)


@dataclass
class WeightedHistogram:
    edges: np.ndarray
    sumw: np.ndarray
    sumw2: np.ndarray
    underflow: tuple[float, float]  # sumw, sumw2
    overflow: tuple[float, float]


def histogram_sumw2(values, edges, weights=None):
    """Raw sumw/sumw2 and flows; NumPy semantics include the final right edge.

    Finite 1D values and explicit finite increasing edges are required. Negative
    weights are accepted; normalization and statistical interpretation are caller
    responsibilities. Correlated-event covariance is not estimated here.
    """
    x, b = np.asarray(values, dtype=float), np.asarray(edges, dtype=float)
    w = np.ones(x.shape, dtype=float) if weights is None else np.asarray(weights, dtype=float)
    if x.ndim != 1 or w.shape != x.shape:
        raise ValueError("values and weights must be matching 1D arrays")
    if b.ndim != 1 or len(b) < 2 or not np.all(np.isfinite(b)) or not np.all(np.diff(b) > 0):
        raise ValueError("edges must be finite and strictly increasing")
    if not np.all(np.isfinite(x)) or not np.all(np.isfinite(w)):
        raise ValueError("non-finite values/weights require an explicit caller policy")
    # Keep the invariant visible: signed yield and positive variance are different.
    with np.errstate(over="raise", invalid="raise"):
        squared = w * w
        sums = np.histogram(x, bins=b, weights=w)[0]
        variances = np.histogram(x, bins=b, weights=squared)[0]
        flows = []
        for mask in (x < b[0], x > b[-1]):
            flows.append((float(w[mask].sum()), float(squared[mask].sum())))
    if not np.all(np.isfinite(sums)) or not np.all(np.isfinite(variances)):
        raise ValueError("histogram accumulation overflowed")
    return WeightedHistogram(b.copy(), sums, variances, *flows)


def save_figure(fig, stem, *, metadata=None, overwrite=False):
    """Save vector-capable PDF, native 300 dpi PNG, and a JSON sidecar.

    Call inside plot_style so font/layout settings also apply at save time.
    Existing targets are refused unless overwrite=True. JSON's analysis field
    contains only caller-supplied facts; this function does not verify them.
    """
    stem = Path(stem)
    if stem.suffix.lower() in {".pdf", ".png", ".json"}:
        raise ValueError("provide a filename stem without .pdf/.png/.json")
    paths = {kind: Path(str(stem) + "." + kind) for kind in ("pdf", "png", "json")}
    occupied = [str(p) for p in paths.values() if p.exists()]
    if occupied and not overwrite:
        raise FileExistsError("existing outputs: " + ", ".join(occupied))
    payload = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "matplotlib": mpl.__version__},
        "figure_inches": [float(x) for x in fig.get_size_inches()],
        "png_dpi": 300,
        "analysis": {} if metadata is None else metadata,
    }
    # Validate supplied metadata before writing any output.
    encoded = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    stem.parent.mkdir(parents=True, exist_ok=True)
    # Render all formats successfully before replacing final paths.
    with tempfile.TemporaryDirectory(prefix=".research-plot-", dir=stem.parent) as tmp:
        for kind in ("pdf", "png"):
            fig.savefig(Path(tmp) / ("figure." + kind), format=kind, dpi=300,
                        facecolor="white", transparent=False, bbox_inches=None)
        (Path(tmp) / "figure.json").write_text(encoded, encoding="utf-8")
        for kind, destination in paths.items():
            (Path(tmp) / ("figure." + kind)).replace(destination)
    return paths
