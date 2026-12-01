"""Checks for the hook that lists each section's index page as "Overview"."""

from types import SimpleNamespace
import unittest

from section_overview import Overview, add_overviews


def page(url, index=False, active=False):
    return SimpleNamespace(is_section=False, is_index=index, url=url, active=active)


def section(title, *children):
    return SimpleNamespace(is_section=True, title=title, children=list(children))


class SectionOverviewTests(unittest.TestCase):
    def test_adds_overview_after_the_index_page(self):
        index, other = page("phmpt/", index=True), page("phmpt/results/")
        nav = [page(""), section("PHMPT reproduction", index, other)]
        add_overviews(nav)
        children = nav[1].children
        self.assertIs(children[0], index)
        self.assertIsInstance(children[1], Overview)
        self.assertEqual((children[1].title, children[1].url, children[1].parent), ("Overview", "phmpt/", nav[1]))
        self.assertIs(children[2], other)

    def test_overview_is_active_with_its_page(self):
        index = page("phmpt/", index=True)
        nav = [section("PHMPT reproduction", index)]
        add_overviews(nav)
        entry = nav[0].children[1]
        self.assertFalse(entry.active)
        index.active = True
        self.assertTrue(entry.active)

    def test_leaves_sections_without_an_index_and_runs_once(self):
        nested = section("Inner", page("a/b/", index=True))
        plain = section("Plain", page("c/"), nested)
        nav = [plain]
        add_overviews(nav)
        add_overviews(nav)
        self.assertEqual(len(plain.children), 2)
        self.assertEqual([type(c).__name__ for c in nested.children], ["SimpleNamespace", "Overview"])


if __name__ == "__main__":
    unittest.main()
