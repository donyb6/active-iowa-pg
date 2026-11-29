import pytest

from app import queries as q
from app.filters import Filters

TOTAL = "SELECT COUNT(*) FROM gold.fact_business_entity"



def scalar(sql):
    return int(q.run(sql).iloc[0, 0])


def test_kpis_total_matches_fact():
    assert int(q.kpis().loc[0, "total_entities"]) == scalar(TOTAL)
    
    
def test_category_share_adds_up():
    assert int(q.category_share()["entities"].sum()) == scalar(TOTAL)
    
    
def test_types_breakdown_adds_up():
    assert int(q.types_breakdown()["entities"].sum()) == scalar(TOTAL)
    

@pytest.mark.parametrize("role", ["HEAD_OFFICE", "REGISTERED_AGENT"])
def test_region_split_adds_up(role):
    assert int(q.region_split(role)["entities"].sum()) == scalar(TOTAL)
    
    
def test_by_year_covers_every_dated_entity():
    dated = scalar("SELECT COUNT(*) FROM gold.fact_business_entity WHERE effective_date_key <> -1")
    assert int(q.entities_by_year()["entities"].sum()) == dated
    
    
@pytest.mark.parametrize("role,status_col", [("HEAD_OFFICE", "ho_coord_status"), ("REGISTERED_AGENT", "ra_coord_status")])
def test_density_grid_covers_every_ok_coordinate(role, status_col):
    ok = scalar(f"SELECT COUNT(*) FROM gold.fact_business_entity WHERE {status_col} = 'OK'")
    grid = q.density_grid(role, south=-90, north=90, west=-180, east=180)
    assert int(grid["entity_count"].sum()) == ok
    

def test_agent_buckets_cover_every_agent():
    agents = scalar("SELECT COUNT(DISTINCT registered_agent) FROM gold.fact_business_entity")
    assert int(q.agent_size_buckets()["agents"].sum()) == agents
    
    
def test_top_cities_sorted_and_limited():
    df = q.top_cities("HEAD_OFFICE", "IOWA", limit=10)
    assert len(df) <= 10
    assert df["entities"].is_monotonic_decreasing


def test_role_whitelist_rejects_unknown_role():
    with pytest.raises(KeyError):
        q.top_cities("x; DROP TABLE gold.fact_business_entity", "IOWA")
        

def test_app_meta_matches_fact():
    assert int(q.app_meta().loc[0, "total_entities"]) == scalar(TOTAL)
    
    
def test_country_counts_cover_every_non_us_head_office():
    expected = scalar("""
        SELECT COUNT(*) FROM gold.fact_business_entity AS f
        JOIN gold.dim_location AS l ON l.location_key = f.ho_location_key
        WHERE l.region_group IN ('INTERNATIONAL', 'US TERRITORY')""")
    assert int(q.country_counts()["entities"].sum()) == expected
    
    
def test_state_counts_cover_every_other_state_head_office():
    expected = scalar("""
        SELECT COUNT(*) FROM gold.fact_business_entity AS f
        JOIN gold.dim_location AS l ON l.location_key = f.ho_location_key
        WHERE l.region_group = 'OTHER US STATE' AND l.state ~ '^[A-Z]{2}$'""")
    assert int(q.state_counts()["entities"].sum()) == expected
    
    
def test_cities_outside_iowa_excludes_iowa():
    df = q.cities_outside_iowa(limit=50)
    assert len(df) <= 50
    assert "IOWA" not in set(df["region_group"])
    

def test_coord_coverage_adds_up():
    assert int(q.coord_coverage_by_region()["entities"].sum()) == scalar(TOTAL)
    

def test_category_filter_matches_direct_count():
    llc = scalar("""SELECT COUNT(*) FROM gold.fact_business_entity AS f
        JOIN gold.dim_corporation_type AS t ON t.corporation_type_key = f.corporation_type_key
        WHERE t.category = 'LLC'""")
    assert int(q.kpis(Filters(categories=("LLC",))).loc[0, "total_entities"]) == llc
    
    
def test_year_filter_matches_direct_count():
    direct = scalar("""SELECT COUNT(*) FROM gold.fact_business_entity AS f
        JOIN gold.dim_date AS d ON d.date_key = f.effective_date_key
        WHERE d.calendar_year BETWEEN 2010 AND 2020""")
    got = q.kpis(Filters(year_from=2010, year_to=2020)).loc[0, "total_entities"]
    assert int(got) == direct


def test_density_respects_filters():
    ok = scalar("""SELECT COUNT(*) FROM gold.fact_business_entity AS f
        JOIN gold.dim_corporation_type AS t ON t.corporation_type_key = f.corporation_type_key
        WHERE f.ho_coord_status = 'OK' AND t.category = 'LLC'""")
    grid = q.density_grid("HEAD_OFFICE", -90, 90, -180, 180, 2, Filters(categories=("LLC",)))
    assert int(grid["entity_count"].sum()) == ok
    
    
def test_timeline_grid_covers_every_mapped_iowa_entity():
    expected = scalar("""SELECT COUNT(*) FROM gold.fact_business_entity f
        JOIN gold.dim_date d ON d.date_key = f.effective_date_key
        WHERE f.ho_coord_status = 'OK' AND d.calendar_year IS NOT NULL
          AND f.ho_latitude BETWEEN 40.3 AND 43.6
          AND f.ho_longitude BETWEEN -96.7 AND -90.0""")
    assert int(q.grid_by_year()["entities"].sum()) == expected
    

def test_search_hides_corporation_number():
    df = q.search_entities("llc", Filters(), 5)
    assert len(df) <= 5
    assert not any("corp" in c.lower() for c in df.columns)


def test_search_treats_underscore_literally():
    df = q.search_entities("a_c", Filters(), 25)
    assert all("a_c" in n.lower() for n in df["name"])