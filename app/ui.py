from html import escape
from string import Template, capwords

import pandas as pd
import streamlit as st

FONT = "Google Sans Flex, Inter, system-ui, sans-serif"
MONO = "JetBrains Mono, ui-monospace, Consolas, monospace"

PALETTES = {
    "dark": {
        "text": "#e9ecf1", "card": "#161a21", "border": "#262c38", "muted": "#9aa3b2",
        "grid": "#262c38", "accent": "#f59e42", "kpi_top": "#5b9bff",
        "map_style": "carto-darkmatter", "ramp": ["#16264a", "#4c8df6", "#e4eeff"],
        "ok_bg": "#13241c", "ok_border": "#2c4a3a", "ok_text": "#6fe0a8",
    },
    "light": {
        "text": "#1a1d24", "card": "#ffffff", "border": "#dfe3ea", "muted": "#5b6472",
        "grid": "#e6e9ef", "accent": "#c2570a", "kpi_top": "#2f6fe0",
        "map_style": "carto-positron", "ramp": ["#dbe8ff", "#4c8df6", "#0b2a8a"],
        "ok_bg": "#e7f6ee", "ok_border": "#b7e1c9", "ok_text": "#14683d",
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
    return {CATEGORY_LABELS[k]: v for k, v in CATEGORY_LABELS.items()}


# text helpers
def pretty_city(name):
    return capwords(name) if isinstance(name, str) else name

def pretty_category(name):
    return CATEGORY_LABELS.get(name, capwords(str(name)))


def country_name(code):
    return COUNTRY_NAMES.get(code, code)


def pct(part, whole, digits=1):
    return f"{float(part) / float(whole):.{digits}%}"