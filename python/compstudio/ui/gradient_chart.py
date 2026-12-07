"""Per-specimen stiffness-gradient chart: the picked points, the two points giving the highest gradient and the gradient line.

Rendered with Plotly in the app and with matplotlib for export (PNG / SVG / PDF, light theme for reports).
"""
from __future__ import annotations

import numpy as np

from .common import C, PALETTE, layout


def chart_info(name: str, series: dict, proc: dict, th: dict | None = None) -> dict:
    """Chart data with displacement and force shifted so the recorded curve starts at (0, 0) (chart and exported points).

    The analysis works on the toe-corrected curve; the shift only moves the plot and does not change k.
    x0 is where the stiffness line through the gradient points now crosses zero load.
    """
    g0 = proc["grad"]
    d, P = np.asarray(proc["d"], float), np.asarray(proc["P"], float)
    ok = np.isfinite(d) & np.isfinite(P)
    s, p0 = (float(d[ok][0]), float(P[ok][0])) if ok.any() else (0.0, 0.0)
    g = dict(g0, pd=np.asarray(g0["pd"], float) - s, pP=np.asarray(g0["pP"], float) - p0, d1=g0["d1"] - s, d2=g0["d2"] - s,
             P1=g0["P1"] - p0, P2=g0["P2"] - p0, d_end=g0["d_end"] - s)
    k = proc["k"]
    x0 = g["d1"] - g["P1"] / k if k else -s
    return dict(
        name=name, series=series.get("name", ""), k=k, g=g, d=d - s, P=P - p0, Pmax=proc["Pmax"] - p0, d_at_Pmax=proc["d_at_Pmax"] - s,
        r2=proc["r2_fit"], n=len(g["pd"]), min_dx=float(series.get("minDx", 1.0)), x0=x0, d_shift=s,
        k_th=th["k"] if th else None,
    )


def summary_lines(ci: dict, theory=True) -> list[str]:
    g = ci["g"]
    return [f"k = {ci['k']:.1f} N/mm" + (f"  (theory {ci['k_th']:.0f}, ratio {ci['k'] / ci['k_th']:.3f})" if theory and ci.get("k_th") else ""),
            f"point 1: δ = {g['d1']:.3f} mm, P = {g['P1']:.0f} N",
            f"point 2: δ = {g['d2']:.3f} mm, P = {g['P2']:.0f} N",
            f"Δδ = {g['d2'] - g['d1']:.3f} mm (min {ci['min_dx']:g} mm), ΔP = {g['P2'] - g['P1']:.0f} N",
            f"{ci['n']} points picked, {g['n_inside']} in the elastic region (δ ≤ {g['d_end']:.2f} mm)",
            (f"{g['n_linear']:,} of {g['n_pairs']:,} pairs linear (R² ≥ {g['r2_min']:g})" if g["linear"]
             else f"NO pair reaches R² ≥ {g['r2_min']:g}: unconstrained maximum shown"),
            f"segment R² = {g['r2']:.4f};  P max = {ci['Pmax']:.0f} N"]


def _line(ci, k):
    """Stiffness line from the toe point x0 (zero load) to 25 % beyond the far gradient point."""
    g, x0 = ci["g"], ci.get("x0", 0.0)
    span = max(g["d1"], g["d2"]) - x0
    xe = x0 + (span * 1.25 if span > 0 else 1.0)
    return [x0, xe], [0, k * (xe - x0)]


def plotly_fig(ci: dict) -> dict:
    g = ci["g"]
    data = [
        dict(type="scatter", x=ci["d"].tolist(), y=ci["P"].tolist(), mode="lines", name="recorded curve", line=dict(color="#6b7385", width=1)),
        dict(type="scatter", x=g["pd"].tolist(), y=g["pP"].tolist(), mode="markers", name=f"{ci['n']} picked points",
             marker=dict(color=PALETTE[0], size=4)),
        dict(type="scatter", x=_line(ci, ci["k"])[0], y=_line(ci, ci["k"])[1], mode="lines", name=f"max. gradient k = {ci['k']:.1f} N/mm", line=dict(color=C["warn"], width=2)),
        dict(type="scatter", x=[g["d1"], g["d2"]], y=[g["P1"], g["P2"]], mode="markers+text", name="gradient points",
             text=["  1", "  2"], textposition="middle right", textfont=dict(color=C["warn"]),
             marker=dict(color=C["warn"], size=13, symbol="circle-open", line=dict(width=3))),
        dict(type="scatter", x=[ci["d_at_Pmax"]], y=[ci["Pmax"]], mode="markers", name="peak", marker=dict(color=C["bad"], size=9, symbol="diamond")),
    ]
    a, b = sorted((g["i1"], g["i2"]))
    data.insert(2, dict(type="scatter", x=g["pd"][a:b + 1].tolist(), y=g["pP"][a:b + 1].tolist(), mode="markers", name="linear segment",
                        marker=dict(color=C["warn"], size=5)))
    if ci.get("k_th"):
        data.append(dict(type="scatter", x=_line(ci, ci["k_th"])[0], y=_line(ci, ci["k_th"])[1], mode="lines", name=f"theory k = {ci['k_th']:.0f} N/mm",
                         line=dict(color="white", width=1.5, dash="dash")))
    lay = layout(f"{ci['name']} — stiffness from the highest two-point gradient", "displacement from start of curve (mm)", "load from start of curve (N)", height=520)
    lay["annotations"] = [dict(xref="paper", yref="paper", x=0.99, y=0.02, xanchor="right", yanchor="bottom", align="left", showarrow=False,
                               text="<br>".join(summary_lines(ci)), font=dict(size=11, family="Consolas, monospace"),
                               bgcolor="rgba(20,23,30,0.85)", bordercolor=C["border"], borderpad=6)]
    lay["legend"] = dict(x=0.01, y=0.99, bgcolor="rgba(0,0,0,0)")
    lay["shapes"] = [dict(type="line", x0=g["d_end"], x1=g["d_end"], yref="paper", y0=0, y1=1, line=dict(color=C["border"], dash="dot"))]
    lay["annotations"].append(dict(x=g["d_end"], yref="paper", y=1.0, text=" end of elastic region", showarrow=False, xanchor="left",
                                   font=dict(size=10, color="#9aa3b2")))
    return dict(data=data, layout=lay)


def save_matplotlib(ci: dict, path: str, dpi=200):
    """Write the chart to path (format from the extension: .png, .svg or .pdf)."""
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.figure import Figure

    g = ci["g"]
    fig = Figure(figsize=(9, 6), dpi=dpi, layout="constrained")
    ax = fig.add_subplot()
    ax.plot(ci["d"], ci["P"], color="#9aa3b2", lw=0.9, label="recorded curve", zorder=1)
    ax.plot(g["pd"], g["pP"], "o", ms=2.8, color="#2f6fdf", label=f"{ci['n']} picked points", zorder=2)
    a, b = sorted((g["i1"], g["i2"]))
    ax.plot(g["pd"][a:b + 1], g["pP"][a:b + 1], "o", ms=3.2, color="#e08a00", label="linear segment", zorder=2)
    ax.axvline(g["d_end"], color="#9aa3b2", lw=0.8, ls=":", zorder=0)
    ax.annotate(" end of elastic region", (g["d_end"], 1.0), xycoords=("data", "axes fraction"), va="top", fontsize=7, color="#6b7385")
    ax.plot(*_line(ci, ci["k"]), color="#e08a00", lw=1.8, label=f"max. gradient k = {ci['k']:.1f} N/mm", zorder=3)
    ax.plot([g["d1"], g["d2"]], [g["P1"], g["P2"]], "o", ms=11, mfc="none", mec="#e08a00", mew=2.2, label="gradient points", zorder=4)
    for lbl, x, y in (("1", g["d1"], g["P1"]), ("2", g["d2"], g["P2"])):
        ax.annotate(lbl, (x, y), xytext=(8, -4), textcoords="offset points", color="#e08a00", fontweight="bold")
    ax.plot([ci["d_at_Pmax"]], [ci["Pmax"]], "D", ms=6, color="#c0392b", label="peak", zorder=4)
    ax.set_xlabel("displacement from start of curve (mm)")
    ax.set_ylabel("load from start of curve (N)")
    ax.set_title(f"{ci['name']}" + (f" — {ci['series']}" if ci.get("series") else ""), fontsize=11)
    ax.grid(True, color="#e3e6ea", lw=0.6)
    ax.set_xlim(left=min(0, float(np.nanmin(ci["d"]))))
    ax.set_ylim(bottom=min(0, float(np.nanmin(ci["P"]))))
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    ax.text(0.99, 0.02, "\n".join(summary_lines(ci, theory=False)), transform=ax.transAxes, ha="right", va="bottom", fontsize=8, family="monospace",
            bbox=dict(boxstyle="round,pad=0.5", fc="white", ec="#c9ced6"))
    fig.savefig(path)


def points_txt(ci: dict, d_zero: bool = False) -> tuple[str, str]:
    """Force (kN, from the first recorded point) and toe-corrected deflection (mm), of the picked points: one value per line, decimal comma."""
    rows = points_csv_rows(ci, d_zero)
    nl = chr(10)
    return nl.join(r[0] for r in rows) + nl, nl.join(r[1] for r in rows) + nl


def points_csv_rows(ci: dict, d_zero: bool = False):
    """Two columns per picked point: load in kN (from the first recorded point) and displacement in mm, decimal comma
    (written with ';'). The displacement is toe-corrected, or with d_zero (set per test) shifted to start at 0 like the chart."""
    g, s = ci["g"], (0.0 if d_zero else ci.get("d_shift", 0.0))
    return [[f"{y / 1000:.6g}".replace(".", ","), f"{x + s:.6g}".replace(".", ",")] for x, y in zip(g["pd"], g["pP"])]
