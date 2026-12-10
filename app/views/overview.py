from dataclasses import replace

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app import queries as q
from app import ui
from app.filters import current_filters
from app.ui import pct, pretty_category, pretty_city

IOWA_CENTER = {"lat": 41.9, "lon": -93.4}
TINY = {"COOPERATIVE", "FINANCIAL & INSURANCE", "OTHER", "UNKNOWN"}


def _share_tile(flt):
    all_cats = set(q.category_share()["category"])
    picked = set(flt.categories)
    if not picked or picked >= all_cats:
        target = "LLC"
    elif len(picked) == 1:
        target = next(iter(picked))
    else:
        return None
    base = q.category_share(replace(flt, categories=()))
    whole = float(base["entities"].sum())
    if whole == 0:
        return None
    part = float(base.loc[base["category"] == target, "entities"].sum())
    share = part / whole
    return {
        "target": target,
        "label": f"{pretty_category(target)} share",
        "value": f"{share:.2%}" if share < 0.01 else f"{share:.1%}",
        "hint": f"of {int(whole):,}",
    }


def _cumulative(df):
    pv = df.pivot_table(index=["lat", "lon"], columns="year", values="entities",
                        aggfunc="sum", fill_value=0)
    years = range(int(pv.columns.min()), int(pv.columns.max()) + 1)
    pv = pv.reindex(columns=years, fill_value=0).cumsum(axis=1)
    out = pv.reset_index().melt(id_vars=["lat", "lon"], var_name="year", value_name="entities")
    return out[out["entities"] > 0]


def _timeline_map(flt):
    df = q.grid_by_year(flt)
    if df.empty:
        st.info("No mapped entities for this selection.")
        return
    frames = _cumulative(df)
    fig = ui.density_map(frames, "entities", IOWA_CENTER, 6, 560,
                         animation_frame="year", radius=12)
    if fig.frames:
        last = len(fig.frames) - 1
        fig = go.Figure(data=fig.frames[last].data, layout=fig.layout, frames=fig.frames)
        fig.layout.sliders[0].active = last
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
    share = _share_tile(flt)

    tiles = [{"label": "Active entities", "value": f"{total:,}",
              "hint": f"of {all_total:,}" if total != all_total else ""}]
    if share:
        tiles.append({"label": share["label"], "value": share["value"],
                      "hint": share["hint"]})
    tiles += [
        {"label": "Head office in Iowa", "value": pct(iowa, known) if known else "n/a"},
        {"label": "Last 12 months", "value": f"{int(k['new_last_12_months']):,}"},
        {"label": "Iowa cities", "value": f"{int(k['iowa_cities']):,}"},
        {"label": "Registered agents", "value": f"{int(k['agents']):,}"},
    ]
    ui.kpi_row(tiles)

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
                ui.tidy_hbar(fig)
                ui.show(fig, height=290)

    c1, c2, c3 = st.columns(3, gap="medium")
    with c1, st.container(border=True):
        ui.section_label("Entities by category")
        cat = q.category_share(flt).copy()
        cat["group"] = cat["category"].where(~cat["category"].isin(TINY), "OTHER")
        cat = (cat.groupby("group", as_index=False)["entities"].sum()
                  .sort_values("entities", ascending=False))
        cat["label"] = cat["group"].map(pretty_category)
        picked = st.pills("Highlight a category", cat["label"].tolist(),
                          selection_mode="single", key="cat_highlight",
                          label_visibility="collapsed")
        ui.donut(cat, "label", "entities", ui.category_colors(), picked)
    with c2, st.container(border=True):
        ui.section_label("Where head offices are")
        reg = q.region_split("HEAD_OFFICE", flt).copy()
        reg["label"] = reg["region_group"].map(ui.REGION_LABELS)
        fig = px.bar(reg.sort_values("entities"), x="entities", y="label", orientation="h",
                     color_discrete_sequence=[ui.palette()["kpi_top"]])
        ui.tidy_hbar(fig)
        ui.show(fig, height=300)
    with c3, st.container(border=True):
        ui.section_label("Key findings")
        yearly = by_year.groupby("year")["entities"].sum().sort_index()
        bullets = []
        if share:
            bullets.append(f"{pretty_category(share['target'])} entities make up "
                           f"**{share['value']}** of the total.")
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