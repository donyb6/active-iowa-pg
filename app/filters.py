from dataclasses import dataclass


@dataclass(frozen=True)
class Filters:
    categories: tuple = () #empty means every category
    domestic_foreign = tuple = () #empty means all
    year_from: int = 1800
    year_to: int = 2100
    
def current_filters(state):
    years = state.get("f_years") or (1800, 2100)
    return Filters(
        categories=tuple(sorted(state.get("f_categories") or [])),
        domestic_foreign=tuple(sorted(state.get("f_dom") or [])),
        year_from=int(years[0]),
        year_to=int(years[1]),
    )