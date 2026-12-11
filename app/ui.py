import re
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import base64

from html import escape
from string import Template, capwords
from pathlib import Path


FONT = "Google Sans Flex, Inter, system-ui, sans-serif"
MONO = "JetBrains Mono, ui-monospace, Consolas, monospace"
GRID = "rgba(128,128,128,0.25)"
LOGO_PATH = Path(__file__).resolve().parent.parent / "img" / "iowa_flag.png"
_MIME = {".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg",
         ".jpeg": "image/jpeg", ".svg": "image/svg+xml"}

PALETTES = {
    "dark": {
        "accent": "#f59e42", "kpi_top": "#5b9bff",
        "map_style": "carto-darkmatter",
        "ramp": ["#16264a", "#4c8df6", "#e4eeff"],
        "geo_land": "#1c212b", "geo_line": "#3a4252",
    },
    "light": {
        "accent": "#c2570a", "kpi_top": "#2f6fe0",
        "map_style": "carto-positron",
        "ramp": ["#cfe0ff", "#4c8df6", "#0b2a8a"],
        "geo_land": "#eceff4", "geo_line": "#c9cfdb",
    },
}

CATEGORY_LABELS = {
    "LLC": "LLC", "CORPORATION": "Corporation", "NON-PROFIT": "Non-profit",
    "PARTNERSHIP": "Partnership", "COOPERATIVE": "Cooperative",
    "FINANCIAL & INSURANCE": "Financial & insurance", "OTHER": "Other", "UNKNOWN": "Unknown",
}

CATEGORY_COLORS = {
    "LLC": "#4c8df6", "CORPORATION": "#8b5cf6", "NON-PROFIT": "#22c55e",
    "PARTNERSHIP": "#eab308", "COOPERATIVE": "#ec4899",
    "FINANCIAL & INSURANCE": "#06b6d4", "OTHER": "#8b93a1", "UNKNOWN": "#6b7280",
}
REGION_LABELS = {
    "IOWA": "Iowa", "OTHER US STATE": "Other US state", "US TERRITORY": "US territory",
    "INTERNATIONAL": "International", "UNKNOWN": "Unknown",
}
COUNTRY_NAMES = {
    "USA": "United States",
    "CAN": "Canada", "GBR": "United Kingdom", "IND": "India", "PRI": "Puerto Rico",
    "MLT": "Malta", "PHL": "Philippines", "DEU": "Germany", "CHN": "China",
    "VNM": "Vietnam", "AUS": "Australia", "FRA": "France", "IRL": "Ireland",
    "LUX": "Luxembourg", "NLD": "Netherlands", "MEX": "Mexico", "FIN": "Finland",
    "NIU": "Niue", "NOR": "Norway", "PAK": "Pakistan", "POL": "Poland",
    "ARE": "United Arab Emirates", "SWE": "Sweden", "UGA": "Uganda", "URY": "Uruguay",
    "VIR": "US Virgin Islands", "SRB": "Serbia", "AUT": "Austria", "BEL": "Belgium",
    "BIH": "Bosnia and Herzegovina", "BLZ": "Belize", "BRA": "Brazil", "CHE": "Switzerland",
    "COD": "DR Congo", "CYP": "Cyprus", "CZE": "Czechia", "DNK": "Denmark",
    "FLK": "Falkland Islands", "GUM": "Guam", "ISR": "Israel", "ITA": "Italy",
    "KNA": "Saint Kitts and Nevis",
}


#theme
def detected_theme():
    try:
        t = st.context.theme.type
    except Exception:
        return None
    return t if t in ("light", "dark") else None

def theme_type():
    mode = st.session_state.get("map_mode") or "Auto"
    if mode == "Light":
        return "light"
    if mode == "Dark":
        return "dark"
    return detected_theme() or "light"


def palette():
    return PALETTES[theme_type()]


def category_colors():
    """Colours keyed by the display labels the charts use."""
    return {CATEGORY_LABELS[k]: v for k, v in CATEGORY_COLORS.items()}


# text helpers
_ACRONYMS = re.compile(r"\b(Llc|Lc|Llp|Lllp|Pllc|Pc|Lp|Usa)\b")

def pretty_city(name):
    return capwords(name) if isinstance(name, str) else name


def pretty_name(name):
    if not isinstance(name, str):
        return name
    return _ACRONYMS.sub(lambda m: m.group(1).upper(), capwords(name.lower()))


def pretty_category(name):
    return CATEGORY_LABELS.get(name, capwords(str(name)))


def country_name(code):
    return COUNTRY_NAMES.get(code, code)


def pct(part, whole, digits=1):
    return f"{float(part) / float(whole):.{digits}%}"


# css
_CSS = Template("""<style>
[data-testid="stMainBlockContainer"]{padding-top:1.6rem;max-width:1600px}
footer{visibility:hidden}
.ab-eyebrow{font-family:${mono};font-size:11px;letter-spacing:.12em;text-transform:uppercase;opacity:.7}
.ab-muted{opacity:.7;font-size:12px}
.ab-head{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;margin-bottom:14px}
h1.ab-title{font-size:28px!important;font-weight:600!important;margin:2px 0 0!important;padding:0!important;line-height:1.2!important}
.ab-pill{display:inline-flex;gap:6px;align-items:center;border:1px solid rgba(34,197,94,.55);background:rgba(34,197,94,.14);color:inherit;border-radius:99px;padding:4px 12px;font-size:12px}
.ab-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:14px}
.ab-kpi{padding:12px;border:1px solid rgba(128,128,128,.4);border-radius:8px}
.ab-kpi b{display:block;font-size:26px;font-weight:600;margin-top:4px}
.ab-brand{display:flex;gap:10px;align-items:center}
.ab-logo{width:36px;height:36px;border-radius:10px;background:${accent}}
.ab-flag{display:block;height:36px;width:auto;border-radius:4px;border:1px solid rgba(128,128,128,.4)}
.ab-big{font-size:34px;font-weight:600;line-height:1.1}
.ab-tag{display:inline-block;border-radius:99px;padding:3px 10px;font-size:12px;border:1px solid rgba(128,128,128,.4);margin:4px 6px 0 0}
.ab-fact{display:flex;justify-content:space-between;gap:12px;padding:9px 0;border-top:1px solid rgba(128,128,128,.25);font-size:14px}
</style>""")

def inject_css():
    st.markdown(_CSS.safe_substitute(mono=MONO, **palette()), unsafe_allow_html=True)


#components
def pill(text, tone="ok"):
    return f'<span class="ab-pill">● {escape(text)}</span>'


def freshness(ts):
    day = pd.Timestamp(ts).strftime("%d %b %Y")
    return f'<span class="ab-muted">Refreshed {day}</span>'


def section_label(text):
    st.markdown(f'<div class="ab-eyebrow">{escape(text)}</div>', unsafe_allow_html=True)


def page_header(eyebrow, title, right=""):
    st.markdown(
        f'<div class="ab-head"><div><div class="ab-eyebrow">{escape(eyebrow)}</div>'
        f'<h1 class="ab-title">{escape(title)}</h1></div><div>{right}</div></div>',
        unsafe_allow_html=True)


def kpi_row(items):
    """items: [{'label': ..., 'value': ..., 'hint': optional}]"""
    tiles = []
    for i in items:
        hint = f'<div class="ab-muted">{escape(i["hint"])}</div>' if i.get("hint") else ""
        tiles.append(
            '<div class="ab-kpi">'
            f'<span class="ab-eyebrow">{escape(i["label"])}</span>'
            f'<b>{escape(str(i["value"]))}</b>{hint}</div>')
    st.markdown(f'<div class="ab-kpis">{"".join(tiles)}</div>', unsafe_allow_html=True)

def _logo_data_uri():
    try:
        if not LOGO_PATH.is_file():
            return None
        mime = _MIME.get(LOGO_PATH.suffix.lower(), "image/png")
        encoded = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{encoded}"
    except OSError:
        return None


def sidebar_identity(total):
    uri = _logo_data_uri()
    logo = (f'<img class="ab-flag" src="{uri}" alt="Flag of Iowa">'
            if uri else '<span class="ab-logo">:material/map:</span>')
    st.markdown(
        f'<div class="ab-brand">{logo}<div>'
        '<div style="font-weight:600;font-size:15px">Iowa Business Atlas</div>'
        '<div class="ab-eyebrow">Active entities</div></div></div>'
        f'<div style="margin-top:16px;margin-bottom:16px"><div class="ab-big">{int(total):,}</div>'
        '<div class="ab-muted">active entities, Iowa Data Hub snapshot</div></div>',
        unsafe_allow_html=True)


def tags(items):
    return "".join(f'<span class="ab-tag">{escape(str(t))}</span>' for t in items)


def facts(rows):
    st.markdown(
        "".join(f'<div class="ab-fact"><span class="ab-muted">{escape(k)}</span>'
                f'<span>{escape(str(v))}</span></div>' for k, v in rows),
        unsafe_allow_html=True)


def filter_note(flt):
    parts = []
    if flt.categories:
        parts.append(", ".join(pretty_category(c) for c in flt.categories))
    if flt.domestic_foreign:
        parts.append(" / ".join(d.title() for d in flt.domestic_foreign))
    if flt.year_from is not None:
        parts.append(f"effective {flt.year_from}–{flt.year_to}")
    if parts:
        st.caption("Filters on: " + " · ".join(parts))


# charts
def style_fig(fig, height=None, is_map=False, margin=None):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, size=13),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
    )
    if height:
        fig.update_layout(height=height)
    if is_map:
        fig.update_layout(map_style=palette()["map_style"], margin=dict(l=0, r=0, t=0, b=0))
    else:
        fig.update_layout(margin=dict(l=8, r=8, t=8, b=8), title_font_size=15, title_x=0)
        for update_axes in (fig.update_xaxes, fig.update_yaxes):
            update_axes(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID)
    if margin:
        fig.update_layout(margin=margin)
    return fig

def style_geo(fig):
    p = palette()
    fig.update_geos(bgcolor="rgba(0,0,0,0)", showland=True, landcolor=p["geo_land"],
                    showcountries=True, countrycolor=p["geo_line"], showcoastlines=True,
                    coastlinecolor=p["geo_line"], showsubunits=True,
                    subunitcolor=p["geo_line"], showlakes=False, showframe=False)
    return fig


def show(fig, height=None, is_map=False, margin=None, **kwargs):
    st.plotly_chart(style_fig(fig, height, is_map, margin), width="stretch",
                    theme="streamlit", **kwargs)

def density_map(df, value, center, zoom, height=560, animation_frame=None, radius=10):
    d = df.copy()
    d["z"] = np.log1p(d[value].astype(float))
    zmax = max(float(d["z"].quantile(0.995)), 1.0)
    hover = {"z": False, "lat": False, "lon": False, value: ":,"}
    if animation_frame:
        hover[animation_frame] = False
    fig = px.density_map(
        d, lat="lat", lon="lon", z="z", radius=radius, center=center, zoom=zoom,
        range_color=(0, zmax), color_continuous_scale=palette()["ramp"], height=height,
        animation_frame=animation_frame, hover_data=hover, labels={value: "Entities in cell"})
    ticks = [t for t in (1, 10, 100, 1_000, 10_000) if np.log1p(t) <= zmax]
    fig.update_layout(coloraxis_colorbar=dict(
        title="Entities per cell",
        tickvals=[float(np.log1p(t)) for t in ticks],
        ticktext=[f"{t:,}" for t in ticks]))
    return fig

def tidy_hbar(fig, headroom=1.22):
    values = [float(v) for tr in fig.data for v in (tr.x if tr.x is not None else [])]
    fig.update_traces(texttemplate="%{x:,}", textposition="outside", cliponaxis=False)
    fig.update_layout(xaxis_title=None, yaxis_title=None)
    fig.update_yaxes(showgrid=False, automargin=True)
    if values:
        fig.update_xaxes(range=[0, max(values) * headroom])
    return fig


def donut(df, label, value, colors, selected=None, height=340):
    d = df.reset_index(drop=True)
    if selected not in set(d[label]):
        selected = None
    total = float(d[value].sum())
    share = d[value].astype(float) / total
    grey = "rgba(128,128,128,0.35)"
    on = [selected in (None, lab) for lab in d[label]]
    fig = go.Figure(go.Pie(
        labels=[f"{lab} · {s:.1%}" for lab, s in zip(d[label], share)],   # legend text
        values=d[value], hole=0.58, sort=False,
        marker=dict(colors=[colors.get(lab, "#8b93a1") if o else grey
                            for lab, o in zip(d[label], on)]),
        text=[f"{s:.1%}" if o else "" for s, o in zip(share, on)],
        textinfo="text", textposition="inside", insidetextorientation="horizontal",
        customdata=d[label],
        hovertemplate="<b>%{customdata}</b><br>%{value:,} entities · %{percent}<extra></extra>"))
    if selected:
        row = d[d[label] == selected].iloc[0]
        centre = f"<b>{int(row[value]):,}</b><br>{selected}<br>{row[value] / total:.1%}"
    else:
        centre = f"<b>{int(total):,}</b><br>entities"
    fig.add_annotation(text=centre, x=0.5, y=0.5, showarrow=False, font=dict(size=15))
    fig.update_layout(
        showlegend=True, uniformtext=dict(minsize=11, mode="hide"),
        legend=dict(orientation="h", yanchor="top", y=-0.02, xanchor="center", x=0.5,
                    itemclick=False, itemdoubleclick=False))
    show(fig, height, margin=dict(l=8, r=8, t=8, b=84), config={"displayModeBar": False})
    return fig