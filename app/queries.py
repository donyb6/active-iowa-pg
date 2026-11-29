import os
import sys

import pandas as pd
import streamlit as st

from sqlalchemy import text
from app.filters import Filters

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.db import engine

CACHE_SECONDS = 3600

ROLES = {
    "HEAD_OFFICE": {"loc": "ho_location_key", "lat": "ho_latitude",
                    "lon": "ho_longitude", "status": "ho_coord_status"},
    "REGISTERED_AGENT": {"loc": "ra_location_key", "lat": "ra_latitude",
                         "lon": "ra_longitude", "status": "ra_coord_status"}
}


def _role(role):
    return ROLES[role]

def run(sql, params=None):
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params or {}, coerce_float=True)

NO_FILTERS = Filters()

_JOINS = """
    JOIN gold.dim_corporation_type AS t ON t.corporation_type_key = f.corporation_type_key
    JOIN gold.dim_date AS d ON d.date_key = f.effective_date_key
"""

def _where(flt):
    """SQL for the sidebar filters (needs aliases t and d). Returns (sql, params)."""
    clauses, params = [], {}
    if flt.categories:
        clauses.append("t.category = ANY(:cats)")
        params["cats"] = list(flt.categories)
    if flt.domestic_foreign:
        clauses.append("t.domestic_foreign = ANY(:dom)")
        params["dom"] = list(flt.domestic_foreign)
    if flt.year_from is not None:
        clauses.append("d.calendar_year BETWEEN :y0 AND :y1")
        params["y0"], params["y1"] = flt.year_from, flt.year_to
    return (" AND ".join(clauses) or "TRUE"), params
    
    
    
# caching

#overview
@st.cache_data(ttl=CACHE_SECONDS)
def kpis(flt: Filters = NO_FILTERS):
    where, p = _where(flt)
    return run(f"""
        SELECT COUNT(*) AS total_entities,
               COUNT(*) FILTER (WHERE t.category = 'LLC') AS llcs,
               COUNT(*) FILTER (WHERE l.region_group = 'IOWA') AS iowa_head_offices,
               COUNT(*) FILTER (WHERE l.region_group <> 'UNKNOWN') AS known_head_offices,
               COUNT(*) FILTER (WHERE d.full_date > CURRENT_DATE - 365
                                  AND d.full_date <= CURRENT_DATE) AS new_last_12_months,
               COUNT(DISTINCT l.city) FILTER (WHERE l.region_group = 'IOWA'
                                                AND l.city <> 'UNKNOWN') AS iowa_cities,
               COUNT(DISTINCT f.registered_agent) AS agents
        FROM gold.fact_business_entity AS f
        {_JOINS}
        JOIN gold.dim_location l ON l.location_key = f.ho_location_key
        WHERE {where}
    """, p)
    
@st.cache_data(ttl=CACHE_SECONDS)
def category_share(flt: Filters = NO_FILTERS):
    where, p = _where(flt)
    return run(f"""
        SELECT t.category, COUNT(*) AS entities,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
        FROM gold.fact_business_entity AS f
        {_JOINS}
        WHERE {where}
        GROUP BY t.category
        ORDER BY entities DESC
    """, p)
    
        
#over time
@st.cache_data(ttl=CACHE_SECONDS)
def entities_by_year(flt: Filters = NO_FILTERS):
    where, p = _where(flt)
    return run(f"""
        SELECT d.calendar_year AS year, t.category, COUNT(*) AS entities
        FROM gold.fact_business_entity AS f
        {_JOINS}
        WHERE d.calendar_year IS NOT NULL AND {where}
        GROUP BY d.calendar_year, t.category
        ORDER BY d.calendar_year, t.category
    """, p)

@st.cache_data(ttl=CACHE_SECONDS)
def entities_by_month(year_from=2000):
    return run("""
            SELECT d.calendar_year, d.calendar_month as month,
                d.month_name, COUNT(*) AS entities
            FROM gold.fact_business_entity AS f
            JOIN gold.dim_date AS d 
                ON d.date_key = f.effective_date_key
            WHERE d.calendar_year >= :year_from
            GROUP BY d.calendar_year, d.calendar_month, d.month_name
            ORDER BY d.calendar_year, d.calendar_month
        """, {"year_from": year_from}
        )
    
@st.cache_data(ttl=CACHE_SECONDS)
def types_breakdown():
    return run("""
        SELECT t.category, t.type_description, t.domestic_foreign, COUNT(*) AS entities
        FROM gold.fact_business_entity AS f
        JOIN gold.dim_corporation_type AS t 
            ON t.corporation_type_key = f.corporation_type_key
        GROUP BY t.category, t.type_description, t.domestic_foreign
        ORDER BY entities DESC
    """)


#geography
@st.cache_data(ttl=CACHE_SECONDS)
def region_split(role="HEAD_OFFICE", flt: Filters = NO_FILTERS):
    c = _role(role)
    where, p = _where(flt)
    return run(f"""
        SELECT l.region_group, COUNT(*) AS entities
        FROM gold.fact_business_entity AS f
        {_JOINS}
        JOIN gold.dim_location l ON l.location_key = f.{c['loc']}
        WHERE {where}
        GROUP BY l.region_group
        ORDER BY entities DESC
    """, p)

@st.cache_data(ttl=CACHE_SECONDS)
def top_cities(role="HEAD_OFFICE", region_group="IOWA", limit=20, flt: Filters = NO_FILTERS):
    c = _role(role)
    where, p = _where(flt)
    return run(f"""
        SELECT l.city, l.state, l.country,
               CAST(l.latitude AS DOUBLE PRECISION) AS lat,
               CAST(l.longitude AS DOUBLE PRECISION) AS lon,
               COUNT(*) AS entities
        FROM gold.fact_business_entity AS f
        {_JOINS}
        JOIN gold.dim_location AS l 
            ON l.location_key = f.{c['loc']}
        WHERE l.region_group = :region_group AND l.city <> 'UNKNOWN' AND {where}
        GROUP BY l.city, l.state, l.country, l.latitude, l.longitude
        ORDER BY entities DESC
        LIMIT :limit
    """, {**p, "region_group": region_group, "limit": limit}
    )
    

#maps    
@st.cache_data(ttl=CACHE_SECONDS)
def density_grid(role="HEAD_OFFICE", south=40.3, north=43.6, west=-96.7, east=-90.0,
                 precision=2, flt: Filters = NO_FILTERS):
    """Live grid: precision 2 is about 1 km cells, precision 1 about 11 km."""
    c = _role(role)
    where, p = _where(flt)
    return run(f"""
        SELECT CAST(ROUND(f.{c['lat']}, :prec) AS DOUBLE PRECISION) AS lat,
               CAST(ROUND(f.{c['lon']}, :prec) AS DOUBLE PRECISION) AS lon,
               COUNT(*) AS entity_count
        FROM gold.fact_business_entity AS f
        {_JOINS}
        WHERE f.{c['status']} = 'OK'
          AND f.{c['lat']} BETWEEN :south AND :north
          AND f.{c['lon']} BETWEEN :west AND :east
          AND {where}
        GROUP BY 1, 2
    """, {**p, "prec": precision, "south": south, "north": north,
          "west": west, "east": east}
    )

@st.cache_data(ttl=CACHE_SECONDS)
def grid_by_year(flt: Filters = NO_FILTERS, start_year=1990, south=40.3, north=43.6,
                 west=-96.7, east=-90.0, precision=1):
    """Head offices per grid cell per effective year. Years before start_year fall into it."""
    where, p = _where(flt)
    return run(f"""
        SELECT GREATEST(d.calendar_year, :start_year) AS year,
               CAST(ROUND(f.ho_latitude, :prec) AS DOUBLE PRECISION) AS lat,
               CAST(ROUND(f.ho_longitude, :prec) AS DOUBLE PRECISION) AS lon,
               COUNT(*) AS entities
        FROM gold.fact_business_entity f
        {_JOINS}
        WHERE f.ho_coord_status = 'OK'
          AND d.calendar_year IS NOT NULL
          AND f.ho_latitude BETWEEN :south AND :north
          AND f.ho_longitude BETWEEN :west AND :east
          AND {where}
        GROUP BY 1, 2, 3
        ORDER BY 1, 2, 3
    """, {**p, "start_year": start_year, "prec": precision, "south": south,
          "north": north, "west": west, "east": east}
    )
    
@st.cache_data(ttl=CACHE_SECONDS)
def city_options(role="HEAD_OFFICE"):
    c = _role(role)
    return run(f"""
        SELECT l.city, l.state, COUNT(*) AS entities
        FROM gold.fact_business_entity AS f
        JOIN gold.dim_location AS l 
            ON l.location_key = f.{c['loc']}
        WHERE l.region_group = 'IOWA' AND l.city <> 'UNKNOWN'
        GROUP BY l.city, l.state
        ORDER BY entities DESC
        LIMIT 300
    """)
    
@st.cache_data(ttl=CACHE_SECONDS)
def city_points(city, state, role="HEAD_OFFICE", limit=5000):
    c = _role(role)
    return run(f"""
        SELECT f.corp_number, f.legal_name, t.category,
               CAST(f.{c['lat']} AS DOUBLE PRECISION) AS lat,
               CAST(f.{c['lon']} AS DOUBLE PRECISION) AS lon
        FROM gold.fact_business_entity AS f
        JOIN gold.dim_location AS l 
            ON l.location_key = f.{c['loc']}
        JOIN gold.dim_corporation_type AS t 
            ON t.corporation_type_key = f.corporation_type_key
        WHERE l.city = :city AND l.state = :state AND f.{c['status']} = 'OK'
        ORDER BY MD5(f.corp_number)
        LIMIT :limit
    """, {"city": city, "state": state, "limit": limit}
    )
    
    
# registered agents

@st.cache_data(ttl=CACHE_SECONDS)
def agent_top(limit=25):
    return run("""
        SELECT agent_rank, registered_agent, entity_count, pct_of_entities
        FROM gold.agg_registered_agents
        ORDER BY agent_rank
        LIMIT :limit
    """, {"limit": limit}
    )

@st.cache_data(ttl=CACHE_SECONDS)
def agent_concentration():
    return run("""
        SELECT agent_rank, entity_count, pct_of_entities
        FROM gold.agg_registered_agents
        ORDER BY agent_rank
    """)

@st.cache_data(ttl=CACHE_SECONDS)
def agent_size_buckets():
    return run("""
        WITH a AS (
            SELECT registered_agent, COUNT(*) AS n
            FROM gold.fact_business_entity
            WHERE registered_agent IS NOT NULL
            GROUP BY registered_agent
        )
        SELECT CASE WHEN n = 1  THEN '1 entity'
                    WHEN n < 5  THEN '2-4'
                    WHEN n < 10 THEN '5-9'
                    WHEN n < 100 THEN '10-99'
                    ELSE '100+' END AS size_bucket,
               COUNT(*) AS agents,
               CAST(SUM(n) AS BIGINT) AS entities
        FROM a
        GROUP BY 1
        ORDER BY MIN(n)
    """)
    

# data quality

@st.cache_data(ttl=CACHE_SECONDS)
def quality_flags():
     return run("""
        SELECT 'Head-office city corrected' AS issue,
               COUNT(*) FILTER (WHERE ho_city_corrected) AS rows_affected
        FROM gold.fact_business_entity
        UNION ALL SELECT 'Registered-agent city corrected',
               COUNT(*) FILTER (WHERE ra_city_corrected) FROM gold.fact_business_entity
        UNION ALL SELECT 'Registered-agent ZIP invalid (left blank)',
               COUNT(*) FILTER (WHERE ra_zip_invalidated) FROM gold.fact_business_entity
        UNION ALL SELECT 'No head-office information',
               COUNT(*) FILTER (WHERE ho_location_key = -1) FROM gold.fact_business_entity
        UNION ALL SELECT 'Effective date missing',
               COUNT(*) FILTER (WHERE effective_date_key = -1) FROM gold.fact_business_entity
    """)

@st.cache_data(ttl=CACHE_SECONDS)
def coord_status():
    return run("""
        SELECT 'Head office' AS role, ho_coord_status AS status, COUNT(*) AS entities
        FROM gold.fact_business_entity GROUP BY 2
        UNION ALL
        SELECT 'Registered agent', ra_coord_status, COUNT(*)
        FROM gold.fact_business_entity GROUP BY 2
    """)

@st.cache_data(ttl=CACHE_SECONDS)
def cleaning_by_pass():
    return run("""
        SELECT 'US' AS scope, pass, CAST(SUM(row_count) AS BIGINT) AS rows_changed
        FROM silver.city_corrections
        WHERE pass <> 'UNRESOLVED_short'
        GROUP BY pass
        UNION ALL
        SELECT 'International', pass, CAST(SUM(row_count) AS BIGINT)
        FROM silver.intl_city_corrections
        WHERE proposed <> original
        GROUP BY pass
        ORDER BY 1, 3 DESC
    """)
    
# app shell
@st.cache_data(ttl=CACHE_SECONDS)
def app_meta():
    return run("""
        SELECT COUNT(*) AS total_entities,
               MIN(d.calendar_year) AS year_min,
               MAX(d.calendar_year) AS year_max,
               (SELECT MAX(loaded_at) FROM silver.iowa_businesses) AS refreshed_at
        FROM gold.fact_business_entity AS f
        JOIN gold.dim_date AS d 
            ON d.date_key = f.effective_date_key    
    """)
    
    
# outside iowa
@st.cache_data(ttl=CACHE_SECONDS)
def country_counts(flt: Filters = NO_FILTERS):
    where, p = _where(flt)
    return run(f"""
        SELECT l.country, COUNT(*) AS entities
        FROM gold.fact_business_entity AS f
        {_JOINS}
        JOIN gold.dim_location AS l 
            ON l.location_key = f.ho_location_key
        WHERE l.region_group IN ('INTERNATIONAL', 'US TERRITORY') AND {where}
        GROUP BY l.country
        ORDER BY entities DESC
    """, p)
    
@st.cache_data(ttl=CACHE_SECONDS)
def state_counts(flt: Filters = NO_FILTERS):
    where, p = _where(flt)
    return run(f"""
        SELECT l.state, COUNT(*) AS entities
        FROM gold.fact_business_entity AS f
        {_JOINS}
        JOIN gold.dim_location AS l 
            ON l.location_key = f.ho_location_key
        WHERE l.region_group = 'OTHER US STATE' AND l.state ~ '^[A-Z]{{2}}$' AND {where}
        GROUP BY l.state
        ORDER BY entities DESC
    """, p)
    
@st.cache_data(ttl=CACHE_SECONDS)
def cities_outside_iowa(country=None, limit=300, flt: Filters = NO_FILTERS):
    where, p = _where(flt)
    return run(f"""
        SELECT l.city, l.state, l.country, l.region_group,
               CAST(l.latitude AS DOUBLE PRECISION) AS lat,
               CAST(l.longitude AS DOUBLE PRECISION) AS lon,
               COUNT(*) AS entities
        FROM gold.fact_business_entity AS f
        {_JOINS}
        JOIN gold.dim_location AS l 
            ON l.location_key = f.ho_location_key
        WHERE l.region_group IN ('OTHER US STATE', 'US TERRITORY', 'INTERNATIONAL')
          AND l.city <> 'UNKNOWN'
          AND (CAST(:country AS TEXT) IS NULL OR l.country = :country)
          AND {where}
        GROUP BY l.city, l.state, l.country, l.region_group, l.latitude, l.longitude
        ORDER BY entities DESC
        LIMIT :limit
    """, {**p, "country": country, "limit": limit}
    )
    
@st.cache_data(ttl=CACHE_SECONDS)
def coord_coverage_by_region():
    return run("""
        SELECT l.region_group, f.ho_coord_status AS status, COUNT(*) AS entities
        FROM gold.fact_business_entity AS f
        JOIN gold.dim_location AS l 
            ON l.location_key = f.ho_location_key
        GROUP BY l.region_group, f.ho_coord_status
        ORDER BY l.region_group, f.ho_coord_status
    """)
    
#find an org
@st.cache_data(ttl=CACHE_SECONDS)
def search_entities(term, flt: Filters = NO_FILTERS, limit=25):
    """Name search. The corporation number is deliberately not selected."""
    where, p = _where(flt)
    esc = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return run(f"""
        SELECT f.legal_name AS name, t.category, t.domestic_foreign,
               l.city, l.state, l.country, f.ho_zip,
               d.full_date AS effective_date,
               f.ho_city_corrected, f.ho_coord_status,
               CASE WHEN a.entity_count IS NOT NULL THEN f.registered_agent END AS agent_name,
               a.entity_count AS agent_entities,
               CAST(f.ho_latitude AS DOUBLE PRECISION) AS lat,
               CAST(f.ho_longitude AS DOUBLE PRECISION) AS lon
        FROM gold.fact_business_entity AS f
        {_JOINS}
        JOIN gold.dim_location AS l 
            ON l.location_key = f.ho_location_key
        LEFT JOIN gold.agg_registered_agents AS a   
            ON a.registered_agent = f.registered_agent
        WHERE f.legal_name ILIKE :pat AND {where}
        ORDER BY (f.legal_name ILIKE :starts) DESC, f.legal_name
        LIMIT :limit
    """, {**p, "pat": f"%{esc}%", "starts": f"{esc}%", "limit": limit}
    )