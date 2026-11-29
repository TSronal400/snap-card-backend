import unittest

from app.routers.cards import (
    CATEGORY_FILTERS,
    CATEGORY_FILTER_LABELS,
    RARITY_FILTERS,
    RARITY_FILTER_LABELS,
    get_categories,
    get_tcgdex_filters,
    normalize_filter_values,
)


class _Result:
    def __init__(self, values):
        self._values = values

    def scalars(self):
        return self

    def all(self):
        return self._values


class _Session:
    def execute(self, query):
        if "SELECT DISTINCT category" in str(query):
            return _Result(["PokÃ©mon", "Pokemon", "Trainer", "Special Type"])
        return _Result(["ComÃºn", "Common", "Pikachu Rare"])


class TcgdexFilterTests(unittest.TestCase):
    def test_normalizes_aliases_deduplicates_and_keeps_new_values(self):
        categories = normalize_filter_values(
            ["PokÃ©mon", "Pokemon", "Trainer", "Special Type"],
            CATEGORY_FILTERS,
            CATEGORY_FILTER_LABELS,
        )
        rarities = normalize_filter_values(
            ["ComÃºn", "Common", "Pikachu Rare"],
            RARITY_FILTERS,
            RARITY_FILTER_LABELS,
        )

        self.assertEqual(categories, ["Entrenador", "Pokémon", "Special Type"])
        self.assertEqual(rarities, ["Común", "Pikachu Rare"])

    def test_endpoint_returns_separate_normalized_filter_lists(self):
        result = get_tcgdex_filters(db=_Session())

        self.assertEqual(
            result,
            {
                "categories": ["Entrenador", "Pokémon", "Special Type"],
                "rarities": ["Común", "Pikachu Rare"],
            },
        )

    def test_categories_endpoint_uses_tcgdex_categories(self):
        self.assertEqual(
            get_categories(db=_Session()),
            ["Entrenador", "Pokémon", "Special Type"],
        )


if __name__ == "__main__":
    unittest.main()
