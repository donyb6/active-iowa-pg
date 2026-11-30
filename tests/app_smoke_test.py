import importlib
import inspect
import pandas as pd
import pytest

from app.filters import Filters
from app.views import overview
from pathlib import Path
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent

REQUIRED = {
    "app.filters": ["Filters", "current_filters"],
    "app.ui": [
        "palette", "theme_type", "category_colors", "pretty_city", "pretty_category",
        "pretty_name", "country_name", "pct", "inject_css", "page_header", "freshness",
        "section_label", "kpi_row", "sidebar_identity", "show", "style_fig", "style_geo",
        "tags", "facts", "filter_note", "COUNTRY_NAMES", "REGION_LABELS",
    ],
    "app.queries": [
        "run", "app_meta", "kpis", "category_share", "entities_by_year", "region_split",
        "top_cities", "density_grid", "grid_by_year", "country_counts", "state_counts",
        "cities_outside_iowa", "search_entities", "coord_status", "coord_coverage_by_region",
    ],
    "app.views.overview": ["overview_page"],
    "app.views.geography": ["geography_page"],
}


@pytest.mark.parametrize("module,names", REQUIRED.items())
def test_required_names_exist(module, names):
    mod = importlib.import_module(module)
    missing = [n for n in names if not hasattr(mod, n)]
    assert not missing, f"{module} is missing: {missing}"


def test_palettes_have_matching_keys():
    from app import ui
    assert set(ui.PALETTES["dark"]) == set(ui.PALETTES["light"])
    assert "geo_land" in ui.PALETTES["light"]


def test_category_share_kpi_uses_selected_category_and_unfiltered_denominator(monkeypatch):
    requested_filters = []

    def fake_kpis(flt):
        requested_filters.append(flt)
        return pd.DataFrame([{"total_entities": 2000}])

    monkeypatch.setattr(overview.q, "kpis", fake_kpis)
    flt = Filters(categories=("CORPORATION",), domestic_foreign=("DOMESTIC",),
                  year_from=2020, year_to=2024)

    assert overview._category_share_kpi(flt, 420) == {
        "label": "Corporation share",
        "value": "21.0%",
    }
    assert requested_filters == [
        Filters(categories=(), domestic_foreign=("DOMESTIC",), year_from=2020, year_to=2024)
    ]


def test_category_share_kpi_is_hidden_without_single_category():
    from app.filters import Filters
    from app.views import overview

    assert overview._category_share_kpi(Filters(), 420) is None
    assert overview._category_share_kpi(Filters(categories=("LLC", "CORPORATION")), 420) is None


def test_no_query_touches_the_corporation_number():
    from app import queries
    assert "corp_number" not in inspect.getsource(queries)
    assert not hasattr(queries, "city_points")


def test_shell_and_overview_run():
    at = AppTest.from_file(str(ROOT / "app" / "main.py"), default_timeout=90).run()
    assert len(at.exception) == 0, [e.value for e in at.exception]


def _geography_script():
    from app.views import geography
    geography.geography_page()


@pytest.mark.parametrize("mode", ["Density", "Cities", "World", "Find an organization"])
def test_geography_modes_run(mode):
    at = AppTest.from_function(_geography_script, default_timeout=90)
    at.session_state["geo_mode"] = mode
    at.run()
    assert len(at.exception) == 0, [e.value for e in at.exception]