from dataclasses import replace

import plotly.express as px
import streamlit as st

from app import queries as q
from app import ui
from app.filters import current_filters
from app.ui import pct, pretty_category, pretty_city

IOWA_CENTER = {"lat": 41.9, "lon": -93.4}
TINY = {"COOPERATIVE", "FINANCIAL & INSURANCE", "OTHER", "UNKNOWN"}


def _cumulative(df):
    """cells x years: running totals. each frame shows 'effective through that year'"""
    pv = df.pivot_table(index=["lat", "lon"], columns="year", values="entities",
                        aggfunc="sum", fill_value=0)
    years = range(int(pv.columns.min()), int(pv.columns.max()) + 1)
    pv = pv.reindex(columns=years, fill_value=0).cumsum(axis=1)
    out = pv.reset_index().melt(id_vars=["lat", "lon"], var_name="year", value_name="entities")
    return out[out["entities"] > 0]


def _category_share_kpi(flt, total):
    if len(flt.categories) != 1:
        return None

    denominator_filter = replace(flt, categories=())
    denominator = int(q.kpis(denominator_filter).iloc[0]["total_entities"])
    return {
        "label": f"{pretty_category(flt.categories[0])} share",
        "value": pct(total, denominator),
    }


def _timeline_map(flt):
    df = q.grid_by_year(flt)
    if df.empty:
        st.info("No mapped entities for this selection")
        return
    frames = _cumulative(df)
    last = frames[frames["year"] == frames["year"].max()]
    cap = max(float(last["entities"].quantile(0.99)), 1.0)
    fig = px.density_map(
        frames, lat="lat", lon="lon", z="entities", animation_frame="year", radius=12,
        center=IOWA_CENTER, zoom=6, range_color=(0, cap),
        color_continuous_scale=ui.palette()["ramp"], height=560)
    fig.update_layout(coloraxis_colorbar_title="Entities per cell")
    if fig.frames:  # open on the latest year
        fig.data[0].update(fig.frames[-1].data[0].to_plotly_json())
        fig.layout.sliders[0].active = len(fig.frames) - 1
        fig.layout.sliders[0].currentvalue.prefix = "Effective through "
    ui.show(fig, is_map=True)


def overview_page():
    flt = current_filters(st.session_state)
    meta = q.app_meta().iloc[0]
    ui.page_header("Iowa Data Hub · Active business entities", "Overview",
                   ui.freshness(meta["refreshed_at"]))
    ui.filter_note(flt)
    
    k = q.kpis(flt).iloc[0]
    total = int(k["total_entities"])
    if total == 0:
        st.info("No entities match these filters. Widen them in the sidebar.")
        return
    known, iowa = int(k["known_head_offices"]), int(k["iowa_head_offices"])
    all_total = int(meta["total_entities"])
    kpis = [
        {"label": "Active entities", "value": f"{total:,}", "accent": ui.palette()["accent"],
         "hint": f"of {all_total:,}" if total != all_total else ""},
    ]
    category_share = _category_share_kpi(flt, total)
    if category_share:
        kpis.append(category_share)
    kpis.extend([
        {"label": "Head office in Iowa", "value": pct(iowa, known) if known else "n/a"},
        {"label": "Effective, last 12 months", "value": f"{int(k['new_last_12_months']):,}"},
        {"label": "Iowa cities", "value": f"{int(k['iowa_cities']):,}"},
        {"label": "Registered agents", "value": f"{int(k['agents']):,}"},
    ])
    ui.kpi_row(kpis)
    
    by_year = q.entities_by_year(flt).copy()
    by_year["category_label"] = by_year["category"].map(pretty_category)
    top = q.top_cities("HEAD_OFFICE", "IOWA", 10, flt).copy()
    top["city_label"] = top["city"].map(pretty_city)
    
    left, right = st.columns([2, 1], gap="medium")
    with left:
        with st.container(border=True):
            ui.section_label("Head offices over time · press play")
            _timeline_map(flt)
            st.caption("Each frame adds every entity effective up to that year. Entities "
                       "that have since closed are not in the data.")
    with right:
        with st.container(border=True):
            ui.section_label("Effective year, since 1980")
            recent = by_year[by_year["year"] >= 1980]
            if recent.empty:
                st.caption("Nothing to show.")
            else:
                fig = px.area(recent, x="year", y="entities", color="category_label",
                              color_discrete_map=ui.category_colors())
                fig.update_layout(showlegend=False, xaxis_title=None, yaxis_title=None)
                ui.show(fig, height=250)
        with st.container(border=True):
            ui.section_label("Top Iowa cities")
            if top.empty:
                st.caption("No Iowa head offices for this selection.")
            else:
                fig = px.bar(top.sort_values("entities"), x="entities", y="city_label",
                             orientation="h", color_discrete_sequence=[ui.palette()["kpi_top"]])
                fig.update_traces(texttemplate="%{x:,}", textposition="outside")
                fig.update_layout(xaxis_title=None, yaxis_title=None)
                ui.show(fig, height=290)
                
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1, st.container(border=True):
        ui.section_label("Entities by category")
        cat = q.category_share(flt).copy()
        cat["group"] = cat["category"].where(~cat["category"].isin(TINY), "OTHER")
        cat = (cat.groupby("group", as_index=False)["entities"].sum()
                  .sort_values("entities", ascending=False))
        cat["label"] = cat["group"].map(pretty_category)
        fig = px.pie(cat, names="label", values="entities", hole=0.55, color="label",
                     color_discrete_map=ui.category_colors())
        fig.update_traces(textinfo="label+percent", sort=False)
        fig.update_layout(showlegend=False)
        ui.show(fig, height=300)
    with c2, st.container(border=True):
        ui.section_label("Where head offices are")
        reg = q.region_split("HEAD_OFFICE", flt).copy()
        reg["label"] = reg["region_group"].map(ui.REGION_LABELS)
        fig = px.bar(reg.sort_values("entities"), x="entities", y="label", orientation="h",
                     color_discrete_sequence=[ui.palette()["kpi_top"]])
        fig.update_traces(texttemplate="%{x:,}", textposition="outside")
        fig.update_layout(xaxis_title=None, yaxis_title=None)
        ui.show(fig, height=300)
    with c3, st.container(border=True):
        ui.section_label("Key findings")
        yearly = by_year.groupby("year")["entities"].sum().sort_index()
        bullets = [f"**{pct(k['llcs'], total)}** of these entities are LLCs."]
        if known:
            bullets.append(f"**{pct(iowa, known)}** of entities with a known head office "
                           f"are based in Iowa.")
        if not top.empty and iowa:
            best = top.iloc[0]
            bullets.append(f"**{best['city_label']}** alone holds "
                           f"**{pct(best['entities'], iowa)}** of Iowa head offices.")
        if not yearly.empty:
            half = int(yearly[yearly.cumsum() >= yearly.sum() / 2].index[0])
            bullets.append(f"Half of these entities became effective in **{half}** or later.")
        st.markdown("\n".join(f"- {b}" for b in bullets))
        st.caption("Counts cover entities that are active today.")