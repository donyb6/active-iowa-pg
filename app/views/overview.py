import plotly.express as px
import streamlit as st

from app import queries as q
from app import ui
from app.filters import current_filters
from app.ui import pct, pretty_category, pretty_city

IOWA_CENTER = {"lat": 41.9, "lon": -93.4}
TINY = {"COOPERATIVE", "FINANCIAL & INSURANCE", "OTHER", "UNKNOWN"}