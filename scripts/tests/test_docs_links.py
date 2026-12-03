"""Links between the repository's documents resolve, and the ADR index lists every ADR."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS = [ROOT / "README.md", ROOT / "CLAUDE.md", *sorted((ROOT / "docs").rglob("*.md"))]
# [text](target) with a relative target; external links, mail and in-page anchors are not files.
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def relative_links(document: Path) -> list[str]:
    text = re.sub(r"```.*?```", "", document.read_text(), flags=re.S)  # code blocks are not links
    targets = []
    for target in LINK.findall(text):
        if re.match(r"[a-z]+:", target) or target.startswith("#"):
            continue
        targets.append(target.split("#", 1)[0])
    return [target for target in targets if target]


class LinkTests(unittest.TestCase):
    def test_every_relative_link_points_at_a_file_or_folder_that_exists(self):
        broken = []
        for document in DOCUMENTS:
            for target in relative_links(document):
                resolved = (document.parent / target).resolve()
                # GitHub's own pages linked relatively from the README (../../issues/new/choose) are not files;
                # anything else that points outside the repository, or at nothing, is broken.
                if document.parent == ROOT and re.match(r"\.\./\.\./(issues|pulls|actions|discussions|releases)\b", target):
                    continue
                if ROOT not in resolved.parents and resolved != ROOT or not resolved.exists():
                    broken.append(f"{document.relative_to(ROOT)} -> {target}")
        self.assertEqual(broken, [])

    def test_the_check_sees_the_documents_it_should(self):
        names = {str(path.relative_to(ROOT)) for path in DOCUMENTS}
        self.assertTrue({"README.md", "docs/safety-model.md", "docs/n8n-gates.md", "docs/adr/README.md"} <= names)


class FeatureGuideTests(unittest.TestCase):
    def test_the_feature_form_points_at_the_guide_and_its_hint_names_no_protected_area(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts" / "pipeline"))
        import triage
        form = (ROOT / ".github" / "ISSUE_TEMPLATE" / "feature.yml").read_text()
        link = "https://github.com/zbencz3/kountr/blob/main/docs/features.md"
        self.assertIn(link, form)
        self.assertTrue((ROOT / "docs" / "features.md").exists())
        hint = form.split("value: |", 1)[1].split("  - type:", 1)[0]
        self.assertEqual(triage.protected_matches({"title": "", "body": hint}), [])

    def test_the_guide_is_reachable_from_the_readme_and_the_operating_guide(self):
        self.assertIn("(docs/features.md)", (ROOT / "README.md").read_text())
        self.assertIn("(features.md)", (ROOT / "docs" / "operating.md").read_text())


class LabelCheatsheetTests(unittest.TestCase):
    SHEET = (ROOT / "docs" / "labels.md").read_text()
    LABELS = json.loads((ROOT / "scripts" / "pipeline" / "labels.json").read_text())

    def test_every_label_the_pipeline_uses_is_explained(self):
        for label in self.LABELS:
            name = label["name"]
            family = name.split(":", 1)[0] + ":…" if name.split(":", 1)[0] in ("type", "area", "size", "risk") else name
            self.assertIn(f"`{family}`", self.SHEET, name)

    def test_the_labels_the_owner_adds_say_so_where_labels_are_picked(self):
        described = {label["name"]: label["description"] for label in self.LABELS}
        for name in ("agent:go", "spec:go", "spec:approved"):
            self.assertTrue(described[name].startswith("YOU ADD:"), name)
            self.assertIn(f"**`{name}`**", self.SHEET)
        self.assertFalse(any(d.startswith("YOU ADD:") for n, d in described.items() if n not in ("agent:go", "spec:go", "spec:approved")))
        self.assertTrue(all(len(d) <= 100 for d in described.values()))  # GitHub's limit

    def test_the_new_issue_page_links_the_cheatsheet(self):
        config = (ROOT / ".github" / "ISSUE_TEMPLATE" / "config.yml").read_text()
        self.assertIn("https://github.com/zbencz3/kountr/blob/main/docs/labels.md", config)
        self.assertIn("blank_issues_enabled: false", config)


class AdrIndexTests(unittest.TestCase):
    FOLDER = ROOT / "docs" / "adr"

    def test_the_index_lists_every_adr_once_and_nothing_else(self):
        files = sorted(path.name for path in self.FOLDER.glob("[0-9][0-9][0-9][0-9]-*.md"))
        listed = re.findall(r"\]\(([0-9]{4}-[^)]+\.md)\)", (self.FOLDER / "README.md").read_text())
        self.assertEqual(sorted(listed), files)
        self.assertEqual(len(listed), len(set(listed)))

    def test_adrs_are_numbered_without_gaps_and_carry_date_and_status(self):
        files = sorted(self.FOLDER.glob("[0-9][0-9][0-9][0-9]-*.md"))
        self.assertEqual([int(path.name[:4]) for path in files], list(range(1, len(files) + 1)))
        for path in files:
            head = path.read_text().splitlines()[:3]
            self.assertTrue(head[0].startswith(f"# ADR {path.name[:4]}: "), path.name)
            self.assertRegex(head[2], r"^Date: 2026-\d\d-\d\d.*Status: (accepted|proposed|superseded)", path.name)


if __name__ == "__main__":
    unittest.main()
