"""One shared, colour-blind-safe figure style for posters, papers and the web (2026-11-30).

    from nj_sfincs import style
    style.apply("poster")            # "poster" | "paper" | "web"
    ax.plot(x, y, color=style.C["model"])
    im = ax.pcolormesh(..., cmap=style.CMAP_RESIDUAL)
    style.save(fig, "reports/x/fig_name")   # 300 dpi PNG + vector PDF

Colours
-------
``C`` is a table of ROLES, every hue from the Okabe-Ito set (plus black / greys / two pale
map tints). A role keeps one meaning everywhere; where the same word meant two things the
roles are split: ``land`` / ``map_dry`` (the map background) vs ``site_dry`` (a marker for an
asset that stays dry). ``flood`` (water on dry land) is sky blue; the old off-palette #3F8FCC
is gone.  ``CATEGORICAL`` is the fixed order for series with no role, ``MARKERS`` the shape that
goes with each slot, so identity is never colour alone.  The two light hues (orange, sky blue)
are only ~2.3:1 against white: ``marker_kw`` gives them a dark edge.

Colour maps (Crameri's Scientific Colour Maps, perceptually uniform, colour-vision safe)
    CMAP_RESIDUAL = vik        diverging, replaces RdBu_r (model minus observed; centre = 0)
    CMAP_GROUND   = oleron     topography + bathymetry in one map, replaces ``terrain``
                               (oleron is built so that 0 m falls at the sea/land break when
                               vmin = -vmax; use TwoSlopeNorm(0) for unequal ranges); use
                               ``batlow`` for any other single quantity
    CMAP_DEPTH    = devon_r    flood depth, white (shallow) -> dark navy (deep)

Validation (dataviz ``validate_palette.js``, light mode, 2026-11-30) of CATEGORICAL
(#0072B2 #D55E00 #009E73 #E69F00 #56B4E9 #CC79A7): lightness band PASS, chroma floor PASS,
CVD separation PASS (worst adjacent pair #CC79A7 / #56B4E9, deutan dE 9.6, tritan 25.0),
normal-vision floor PASS (dE 20.0), contrast vs white WARN (orange 2.25, sky blue 2.31:
below 3:1, hence the dark marker edges and the shape encoding).

Credits: see ``CREDITS``.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl

#: Okabe-Ito (2008) hues, by name.
OI = {
    "black": "#000000",
    "orange": "#E69F00",
    "sky": "#56B4E9",
    "green": "#009E73",
    "yellow": "#F0E442",
    "blue": "#0072B2",
    "vermillion": "#D55E00",
    "purple": "#CC79A7",
}

#: Colour ROLES.  Same role = same meaning in every figure.
C = {
    # data
    "model": OI["blue"],  # the model
    "obs": OI["black"],  # observations
    "hit": OI["blue"],  # MOTF / FEMA: both wet
    "miss": OI["orange"],  # observed wet, model dry
    "false": OI["purple"],  # model wet, observed dry
    "wet": OI["vermillion"],  # an asset that floods
    "site_dry": "#999999",  # an asset that stays dry (marker)
    "flood": OI["sky"],  # water on normally-dry land
    "accent": OI["green"],  # river inflows
    "boundary": OI["vermillion"],  # forced (storm-tide) boundary
    "sandy_2012": OI["orange"],
    "sandy_2026": OI["vermillion"],
    # map backgrounds and furniture (neutral tints, not categories)
    "land": "#F2F0EB",
    "map_dry": "#ECE8DE",  # "both dry" in a hit/miss map
    "water": "#DCE9F2",
    "grey": "#C8C8C8",  # outside the scored area
    "grid": "#BBBBBB",
    "ink": "#222222",
    "ink2": "#555555",
}

#: Fixed order for categorical series without a role; with its shape (MARKERS[i]).
CATEGORICAL = [
    OI["blue"],
    OI["vermillion"],
    OI["green"],
    OI["orange"],
    OI["sky"],
    OI["purple"],
]
MARKERS = ["o", "s", "^", "D", "v", "P"]

_LIGHT = {OI["orange"], OI["sky"], OI["yellow"]}

try:
    from cmcrameri import cm as _cm

    CMAP_RESIDUAL = _cm.vik
    CMAP_GROUND = _cm.oleron
    CMAP_DEPTH = _cm.devon_r
except ImportError:  # keep the module importable without cmcrameri
    CMAP_RESIDUAL = "RdBu_r"
    CMAP_GROUND = "terrain"
    CMAP_DEPTH = "Blues"


def marker_kw(colour: str) -> dict:
    """Scatter/plot kwargs: a dark edge for the light hues (low contrast on white)."""
    light = colour.upper() in _LIGHT
    return {"color": colour, "mec": "#222222" if light else colour, "mew": 1.0}


def scatter_kw(colour: str) -> dict:
    """``ax.scatter`` kwargs with the same dark edge for light hues."""
    light = colour.upper() in _LIGHT
    return {
        "c": colour,
        "edgecolors": "#222222" if light else "none",
        "linewidths": 0.8,
    }


# fonts / line widths per target: points as PRINTED (posters are drawn at print size)
_SIZES = {
    "poster": dict(
        font=28,
        title=32,
        label=28,
        tick=26,
        legend=26,
        lw=3.0,
        ms=10,
        axlw=1.5,
        dpi=100,
    ),
    "paper": dict(
        font=8, title=9, label=8, tick=7, legend=7, lw=1.0, ms=4, axlw=0.6, dpi=150
    ),
    "web": dict(
        font=12, title=13, label=12, tick=11, legend=11, lw=1.6, ms=6, axlw=0.8, dpi=110
    ),
}


def apply(target: str = "poster") -> None:
    """SciencePlots ``science`` + ``no-latex`` (no LaTeX on the cluster), then sizes per target."""
    import matplotlib.pyplot as plt
    import scienceplots  # noqa: F401  (registers the styles)

    s = _SIZES[target]
    plt.style.use(["science", "no-latex"])
    mpl.rcParams.update(
        {
            "font.size": s["font"],
            "axes.titlesize": s["title"],
            "axes.labelsize": s["label"],
            "xtick.labelsize": s["tick"],
            "ytick.labelsize": s["tick"],
            "legend.fontsize": s["legend"],
            "lines.linewidth": s["lw"],
            "lines.markersize": s["ms"],
            "axes.linewidth": s["axlw"],
            "axes.prop_cycle": mpl.cycler(color=CATEGORICAL),
            "figure.dpi": s["dpi"],
            "savefig.dpi": 300,
            "pdf.fonttype": 42,
        }
    )
    if target == "poster":
        mpl.rcParams.update(
            {
                "xtick.major.size": 8,
                "ytick.major.size": 8,
                "xtick.minor.size": 4,
                "ytick.minor.size": 4,
            }
        )


def save(fig, path, **kw) -> None:
    """Write ``<path>.png`` (300 dpi) and ``<path>.pdf`` (vector); ``path`` has no extension."""
    p = Path(path)
    for ext in ("png", "pdf"):
        fig.savefig(p.parent / f"{p.name}.{ext}", **kw)
    print("wrote", p.parent / f"{p.name}.png")


CREDITS = (
    "Colours: Okabe & Ito (2008), 'Color Universal Design' (jfly.uni-koeln.de/color). "
    "Colour maps: Crameri, F., Shephard, G.E. & Heron, P.J. (2020), The misuse of colour in "
    "science communication, Nat. Commun. 11, 5444, doi:10.1038/s41467-020-19160-7; "
    "Scientific Colour Maps v8.0, doi:10.5281/zenodo.8035877 (cmcrameri 1.10). "
    "Plot style: SciencePlots, J. D. Garrett, doi:10.5281/zenodo.4106649."
)
