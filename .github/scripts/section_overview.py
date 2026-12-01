"""MkDocs hook: list each section's index page under the section as "Overview".

With navigation.indexes, Material makes a section's index.md the link of the
section title and leaves the page out of the entries below it. A reader who
does not think to click the title never finds the page. This adds an
"Overview" entry, first under the title, that opens the same page; the title
still opens it too. The hook reads the navigation by its attributes, so it
imports nothing from MkDocs and its tests run without it.
"""

TITLE = "Overview"


class Overview:
    """A link entry, like MkDocs' nav Link, to a section's index page; active while that page is shown."""

    is_section = False
    is_page = False
    is_link = True
    children = None

    def __init__(self, page, parent):
        self.title = TITLE
        self.url = page.url
        self.page = page
        self.parent = parent

    @property
    def active(self):
        return self.page.active

    def __repr__(self):
        return f"Overview(url={self.url!r})"


def add_overviews(items):
    """Put an Overview entry after the index page of every section in items, at any depth."""
    for item in items:
        if not getattr(item, "is_section", False):
            continue
        index = next((child for child in item.children if getattr(child, "is_index", False)), None)
        if index is not None and not any(isinstance(child, Overview) for child in item.children):
            item.children.insert(item.children.index(index) + 1, Overview(index, item))
        add_overviews(item.children)
    return items


def on_nav(nav, config, files):
    add_overviews(nav.items)
    return nav
