"""The product docs describe the app as it is: their numbers and names are checked against the code."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs" / "product"
CONSTANTS = (ROOT / "Kount" / "Utilities" / "Constants.swift").read_text()


def swift_list(name: str) -> list[str]:
    body = re.search(rf"static let {name}: \[String\] = \[(.*?)\n    \]", CONSTANTS, re.DOTALL).group(1)
    return re.findall(r'"([^"]+)"', body)


def row(text: str, label: str) -> list[str]:
    """The cells of the Markdown table row that starts with `label`."""
    line = next(line for line in text.splitlines() if line.startswith(f"| {label} |"))
    return [cell.strip() for cell in line.strip("|").split("|")]


class NumbersTests(unittest.TestCase):
    PRODUCT = (DOCS / "product.md").read_text().split("## Free and Pro")[1]

    def test_the_free_and_pro_table_matches_the_constants(self):
        limit = re.search(r"static let freeEventLimit = (\d+)", CONSTANTS).group(1)
        self.assertEqual(row(self.PRODUCT, "Events")[1:], [limit, "Unlimited"])
        self.assertEqual(row(self.PRODUCT, "Icons")[1:], [str(len(swift_list("freeEventIcons"))), str(len(swift_list("eventIcons")))])
        self.assertEqual(row(self.PRODUCT, "Colours")[1:], [str(len(swift_list("freeEventColors"))), str(len(swift_list("eventColors")))])

    def test_the_design_file_quotes_the_same_palette_sizes(self):
        design = (DOCS / "design.md").read_text()
        self.assertIn(f"({len(swift_list('freeEventColors'))} free, {len(swift_list('eventColors'))} with Pro)", design)

    def test_every_free_icon_and_colour_is_also_in_the_full_set(self):
        self.assertLessEqual(set(swift_list("freeEventIcons")), set(swift_list("eventIcons")))
        self.assertLessEqual(set(swift_list("freeEventColors")), set(swift_list("eventColors")))


class NamesTests(unittest.TestCase):
    def test_every_file_or_type_the_docs_name_exists(self):
        swift_files = {path.name for path in ROOT.rglob("*.swift") if ".build" not in path.parts}
        for doc in DOCS.glob("*.md"):
            text = doc.read_text()
            for name in set(re.findall(r"`(?:[A-Za-z/]+/)?([A-Za-z]+\.swift)`", text)):
                self.assertIn(name, swift_files, f"{doc.name} names {name}, which is not in the repository")
            for path in set(re.findall(r"`((?:Kount|KountWidget|Shared|scripts)/[A-Za-z0-9_./]+)`", text)):
                self.assertTrue((ROOT / path).exists(), f"{doc.name} names {path}, which does not exist")

    def test_the_colour_names_in_the_design_file_exist_in_the_theme(self):
        theme = (ROOT / "Kount" / "Theme" / "KountColors.swift").read_text()
        table = (DOCS / "design.md").read_text().split("## Colours")[1].split("## Type")[0]
        names = set(re.findall(r"`([a-z][A-Za-z]+)`", table))
        self.assertGreaterEqual(len(names), 8)
        for name in names:
            self.assertRegex(theme, rf"static let {name}\b", f"design.md names the colour {name}")

    def test_the_identifiers_given_as_examples_are_real(self):
        views = "".join(path.read_text() for path in (ROOT / "Kount" / "Views").rglob("*.swift"))
        for identifier in ("settingsButton", "addEventButton", "whatsNewRow"):
            self.assertIn(f'"{identifier}"', views)

    def test_copy_quoted_as_an_example_is_in_the_app(self):
        sources = "".join(path.read_text() for folder in ("Kount", "KountWidget", "Shared") for path in (ROOT / folder).rglob("*.swift"))
        for text in ("Tap to count anything.", "No Events Yet", "Tap + to count your first thing", "Kountr is locked",
                     "Unlock Everything", "One-time purchase. No subscriptions.", "That event no longer exists.",
                     "Single Counter", "Counter Dashboard", "Add events in Kount"):
            self.assertIn(text, sources, f'the docs quote "{text}"')


class IndexTests(unittest.TestCase):
    def test_the_index_links_every_file_and_the_agent_is_pointed_at_it(self):
        index = (DOCS / "README.md").read_text()
        for doc in DOCS.glob("*.md"):
            if doc.name != "README.md":
                self.assertIn(f"]({doc.name})", index)
        self.assertIn("docs/product/README.md", (ROOT / "CLAUDE.md").read_text())
        self.assertIn("docs/product/known-gaps.md", (ROOT / ".claude" / "skills" / "kountr-change" / "SKILL.md").read_text())


if __name__ == "__main__":
    unittest.main()
