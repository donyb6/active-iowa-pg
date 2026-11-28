from dataclasses import dataclass


@dataclass(frozen=True)
class Filters:
    categories: tuple = () #empty means every category
    domestic_foreign = tuple = () #empty means all
    year_from: int = 1800
    year_to: int = 2100