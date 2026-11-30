from html import escape
from string import Template, capwords

import pandas as pd
import streamlit as st
import re

FONT = "Google Sans Flex, Inter, system-ui, sans-serif"
MONO = "JetBrains Mono, ui-monospace, Consolas, monospace"

PALETTES = {
    "dark": {
        "text": "#e9ecf1", "card": "#161a21", "border": "#262c38", "muted": "#9aa3b2",
        "grid": "#262c38", "accent": "#f59e42", "kpi_top": "#5b9bff",
        "map_style": "carto-darkmatter", "ramp": ["#16264a", "#4c8df6", "#e4eeff"],
        "ok_bg": "#13241c", "ok_border": "#2c4a3a", "ok_text": "#6fe0a8", "geo_land": "#171c26",
    },
    "light": {
        "text": "#1a1d24", "card": "#ffffff", "border": "#dfe3ea", "muted": "#5b6472",
        "grid": "#e6e9ef", "accent": "#c2570a", "kpi_top": "#2f6fe0",
        "map_style": "carto-positron", "ramp": ["#dbe8ff", "#4c8df6", "#0b2a8a"],
        "ok_bg": "#e7f6ee", "ok_border": "#b7e1c9", "ok_text": "#14683d", "geo_land": "#eceff4",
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


# themes
def theme_type():
    try:
        return "dark" if st.context.theme == "dark" else "light"
    except Exception:
        return "light"
    
def palette():
    return PALETTES[theme_type()]

def category_colors():
    return {CATEGORY_LABELS[k]: CATEGORY_COLORS[k] for k in CATEGORY_LABELS}


# text helpers
def pretty_city(name):
    return capwords(name) if isinstance(name, str) else name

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
.ab-eyebrow{font-family:${mono};font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:${muted}}
.ab-muted{color:${muted};font-size:12px}
.ab-head{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;margin-bottom:14px}
.ab-title{font-size:28px;font-weight:600;margin:2px 0 0;padding:0;line-height:1.2}
.ab-pill{display:inline-flex;gap:6px;align-items:center;border:1px solid ${ok_border};background:${ok_bg};color:${ok_text};border-radius:99px;padding:4px 12px;font-size:12px}
.ab-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:14px}
.ab-kpi{background:${card};border:1px solid ${border};border-top:3px solid ${kpi_top};border-radius:10px;padding:12px 14px}
.ab-kpi b{display:block;font-size:26px;font-weight:600;margin-top:4px}
.ab-brand{display:flex;gap:10px;align-items:center}
.ab-sidebar-identity{padding-bottom:16px}
.ab-logo{width:36px;height:36px;border-radius:10px;background:${accent}}
.ab-big{font-size:34px;font-weight:600;line-height:1.1}
.ab-tag{display:inline-block;border-radius:99px;padding:3px 10px;font-size:12px;border:1px solid ${border};margin:4px 6px 0 0}
.ab-fact{display:flex;justify-content:space-between;gap:12px;padding:9px 0;border-top:1px solid ${border};font-size:14px}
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
    """items: [{'label': ..., 'value': ..., 'hint': optional, 'accent': optional colour}]"""
    tiles = []
    for i in items:
        top = i.get("accent") or palette()["kpi_top"]
        hint = f'<div class="ab-muted">{escape(i["hint"])}</div>' if i.get("hint") else ""
        tiles.append(
            f'<div class="ab-kpi" style="border-top-color:{top}">'
            f'<span class="ab-eyebrow">{escape(i["label"])}</span>'
            f'<b>{escape(str(i["value"]))}</b>{hint}</div>')
    st.markdown(f'<div class="ab-kpis">{"".join(tiles)}</div>', unsafe_allow_html=True)
    
def sidebar_identity(total):
    st.markdown(
        '<div class="ab-sidebar-identity"><div class="ab-brand"><div class="ab-logo"></div><div>'
        '<div style="font-weight:600;font-size:15px">Iowa Business Atlas</div>'
        '<div class="ab-eyebrow">Active entities</div></div></div>'
        f'<div style="margin-top:16px"><div class="ab-big">{int(total):,}</div>'
        '<div class="ab-muted">active entities, Iowa Data Hub snapshot</div></div></div>',
        unsafe_allow_html=True)
    

#charts
def style_fig(fig, height=None, is_map=False):
    p = palette()
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=p["text"], size=13),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
    )
    if height:
        fig.update_layout(height=height)
    if is_map:
        fig.update_layout(map_style=p["map_style"], margin=dict(l=0, r=0, t=0, b=0))
    else:
        fig.update_layout(margin=dict(l=8, r=8, t=8, b=8), title_font_size=15, title_x=0)
        fig.update_xaxes(gridcolor=p["grid"], linecolor=p["grid"], zerolinecolor=p["grid"])
        fig.update_yaxes(gridcolor=p["grid"], linecolor=p["grid"], zerolinecolor=p["grid"])
    return fig

def show(fig, height=None, is_map=False, **kwargs):
    """The one way pages draw a Plotly chart, so every chart follows the theme."""
    st.plotly_chart(style_fig(fig, height, is_map), width="stretch", theme=None, **kwargs)
    

_ACRONYMS = re.compile(r"\b(Llc|Lc|Llp|Lllp|Pllc|Pc|Lp|Usa)\b")


def pretty_name(name):
    if not isinstance(name, str):
        return name
    return _ACRONYMS.sub(lambda m: m.group(1).upper(), capwords(name.lower()))


def tags(items):
    return "".join(f'<span class="ab-tag">{escape(str(t))}</span>' for t in items)


def facts(rows):
    st.markdown(
        "".join(f'<div class="ab-fact"><span class="ab-muted">{escape(k)}</span>'
                f'<span>{escape(str(v))}</span></div>' for k, v in rows),
        unsafe_allow_html=True)


def style_geo(fig):
    p = palette()
    fig.update_geos(bgcolor="rgba(0,0,0,0)", showland=True, landcolor=p["geo_land"],
                    showcountries=True, countrycolor=p["border"], showcoastlines=True,
                    coastlinecolor=p["border"], showsubunits=True, subunitcolor=p["border"],
                    showlakes=False, showframe=False)
    return fig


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