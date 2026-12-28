"""Tests for bookctl.py. Run with: python3 -m unittest discover -s tools -p '*_test.py'."""

from __future__ import annotations

import io
import tempfile
import unittest
from pathlib import Path

import bookctl

SUMMARY = """# Summary

[Preface](preface.md)

# Part I: Orientation

- [Meet the Color Computer]()
- [A Tour of CoCoVM](ch02-a-tour-of-cocovm.md)

---

[Appendix A. Registers]()
[Glossary](glossary.md)
"""

OUTLINE = """# Outline

## Front matter

### Preface

**File:** `src/preface.md` · **Planned:** 6 pages

## Part I: Orientation

Part text with **Planned:** 99 pages that belongs to no chapter.

### 1. Meet the Color Computer

**Planned:** 12 pages

### 2. A Tour of CoCoVM

**Planned:** 14 pages

## Back matter

### Appendix A. Registers

**Planned:** 8 pages

### Glossary

**Planned:** 3 pages
"""

TOUR = """# A Tour of CoCoVM

One two three four five.

![Figure 2-1. The manager.](images/fig-02-01-manager.png)

```rust,ignore
let a = 1;
let b = 2;
```

```basic
10 PRINT "HI"
```

Six seven -- eight.
"""


class ParseSummaryTest(unittest.TestCase):
    def test_entries_in_order_with_kind_and_draft_status(self):
        entries = bookctl.parse_summary(SUMMARY)
        self.assertEqual(
            entries,
            [
                bookctl.Entry("Preface", "preface.md", False),
                bookctl.Entry("Meet the Color Computer", None, True),
                bookctl.Entry("A Tour of CoCoVM", "ch02-a-tour-of-cocovm.md", True),
                bookctl.Entry("Appendix A. Registers", None, False),
                bookctl.Entry("Glossary", "glossary.md", False),
            ],
        )

    def test_part_titles_and_separators_are_skipped(self):
        entries = bookctl.parse_summary("# Summary\n\n# Part I: X\n\n---\n")
        self.assertEqual(entries, [])


class ParseOutlineTest(unittest.TestCase):
    def test_titles_normalized_and_pages_read(self):
        planned = bookctl.parse_outline(OUTLINE)
        self.assertEqual(
            planned,
            {
                "Preface": 6,
                "Meet the Color Computer": 12,
                "A Tour of CoCoVM": 14,
                "Appendix A. Registers": 8,
                "Glossary": 3,
            },
        )

    def test_planned_line_outside_a_chapter_is_ignored(self):
        planned = bookctl.parse_outline("## Part\n\n**Planned:** 5 pages\n")
        self.assertEqual(planned, {})

    def test_chapter_without_planned_line_is_none(self):
        planned = bookctl.parse_outline("### 3. Title\n\ntext\n\n### Glossary\n\n**Planned:** 2 pages\n")
        self.assertEqual(planned, {"Title": None, "Glossary": 2})

    def test_other_h3_headings_are_not_chapters(self):
        planned = bookctl.parse_outline("### Sections\n\n**Planned:** 4 pages\n")
        self.assertEqual(planned, {})


class ChapterStatsTest(unittest.TestCase):
    def test_counts_words_code_and_figures(self):
        stats = bookctl.chapter_stats(TOUR)
        # The heading "A Tour of CoCoVM" (4) + "One two three four five" (5)
        # + "Six seven eight" (3); the image link is not prose and "--" is
        # not a word.
        self.assertEqual(stats.words, 12)
        self.assertEqual(stats.code_lines, 3)
        self.assertEqual(stats.figures, 1)
        expected = 12 / bookctl.WORDS_PER_PAGE + 3 / bookctl.CODE_LINES_PER_PAGE + bookctl.PAGES_PER_FIGURE
        self.assertAlmostEqual(stats.pages, expected)

    def test_rust_fence_without_ignore_is_an_error(self):
        _, _, infos = bookctl.split_prose_and_code("```rust\nfn f() {}\n```\n```rust, noplayground\n```\n```rust,ignore\n```\n")
        errors = bookctl.rust_fence_errors(infos, "ch.md")
        self.assertEqual(errors, ["ch.md: a ```rust fence must be ```rust,ignore"])


class BookFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.src = self.root / "src"
        (self.src / "images").mkdir(parents=True)
        (self.src / "SUMMARY.md").write_text(SUMMARY, encoding="utf-8")
        (self.root / "OUTLINE.md").write_text(OUTLINE, encoding="utf-8")
        (self.src / "preface.md").write_text("# Preface\n\nHello there reader.\n", encoding="utf-8")
        (self.src / "ch02-a-tour-of-cocovm.md").write_text(TOUR, encoding="utf-8")
        (self.src / "glossary.md").write_text("# Glossary\n", encoding="utf-8")
        (self.src / "images" / "fig-02-01-manager.png").write_bytes(b"png")

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, command: str) -> tuple[int, str]:
        out = io.StringIO()
        code = bookctl.main(["--root", str(self.root), command], out=out)
        return code, out.getvalue()


class CheckTest(BookFixture):
    def test_consistent_book_passes(self):
        code, output = self.run_main("check")
        self.assertEqual((code, output), (0, "ok\n"))

    def test_missing_linked_file_is_reported(self):
        (self.src / "glossary.md").unlink()
        code, output = self.run_main("check")
        self.assertEqual(code, 1)
        self.assertIn("SUMMARY.md: missing file glossary.md for 'Glossary'", output)
        self.assertIn("1 problem(s)", output)

    def test_orphan_chapter_file_is_reported(self):
        (self.src / "ch09-orphan.md").write_text("# Orphan\n", encoding="utf-8")
        code, output = self.run_main("check")
        self.assertEqual(code, 1)
        self.assertIn("src/ch09-orphan.md: not listed in SUMMARY.md", output)

    def test_missing_image_is_reported(self):
        (self.src / "images" / "fig-02-01-manager.png").unlink()
        code, output = self.run_main("check")
        self.assertEqual(code, 1)
        self.assertIn("src/ch02-a-tour-of-cocovm.md: missing image images/fig-02-01-manager.png", output)

    def test_remote_image_is_not_checked(self):
        (self.src / "glossary.md").write_text("# G\n\n![x](https://example.org/x.png)\n", encoding="utf-8")
        code, _ = self.run_main("check")
        self.assertEqual(code, 0)

    def test_image_inside_code_fence_is_not_checked(self):
        (self.src / "glossary.md").write_text("# G\n\n```md\n![x](images/nope.png)\n```\n", encoding="utf-8")
        code, _ = self.run_main("check")
        self.assertEqual(code, 0)

    def test_rust_fence_in_chapter_is_reported(self):
        (self.src / "glossary.md").write_text("# G\n\n```rust\nfn f() {}\n```\n", encoding="utf-8")
        code, output = self.run_main("check")
        self.assertEqual(code, 1)
        self.assertIn("glossary.md: a ```rust fence must be ```rust,ignore", output)

    def test_outline_and_summary_title_mismatch_is_reported_both_ways(self):
        outline = OUTLINE.replace("### 2. A Tour of CoCoVM", "### 2. A Tour of the Emulator")
        (self.root / "OUTLINE.md").write_text(outline, encoding="utf-8")
        code, output = self.run_main("check")
        self.assertEqual(code, 1)
        self.assertIn("OUTLINE.md: no chapter heading for 'A Tour of CoCoVM'", output)
        self.assertIn("SUMMARY.md: no entry for outline chapter 'A Tour of the Emulator'", output)
        self.assertIn("2 problem(s)", output)

    def test_chapter_without_page_budget_is_reported(self):
        outline = OUTLINE.replace("**Planned:** 3 pages", "")
        (self.root / "OUTLINE.md").write_text(outline, encoding="utf-8")
        code, output = self.run_main("check")
        self.assertEqual(code, 1)
        self.assertIn("OUTLINE.md: 'Glossary' has no **Planned:** N pages line", output)


class StatsTest(BookFixture):
    def test_rows_and_totals(self):
        code, output = self.run_main("stats")
        self.assertEqual(code, 0)
        lines = output.splitlines()
        self.assertEqual(len(lines), 9)
        self.assertRegex(lines[1], r"^Preface\s+written\s+4\s+0\s+0\s+0\.0\s+6$")
        self.assertRegex(lines[2], r"^Meet the Color Computer\s+draft\s+0\s+0\s+0\s+0\.0\s+12$")
        self.assertRegex(lines[3], r"^A Tour of CoCoVM\s+written\s+12\s+3\s+1\s+0\.5\s+14$")
        self.assertRegex(lines[4], r"^Appendix A\. Registers\s+draft\s+0\s+0\s+0\s+0\.0\s+8$")
        self.assertEqual(lines[7], "3 of 5 chapters written, about 1 pages")
        self.assertEqual(lines[8], f"planned 43 pages, floor {bookctl.MIN_BOOK_PAGES}")

    def test_chapter_missing_from_outline_shows_dash(self):
        outline = OUTLINE.replace("### Glossary\n\n**Planned:** 3 pages\n", "")
        (self.root / "OUTLINE.md").write_text(outline, encoding="utf-8")
        _, output = self.run_main("stats")
        self.assertRegex(output.splitlines()[5], r"^Glossary\s+written\s+1\s+0\s+0\s+0\.0\s+-$")


class SourcesTest(BookFixture):
    def test_existing_files_in_reading_order(self):
        code, output = self.run_main("sources")
        self.assertEqual(code, 0)
        self.assertEqual(output.splitlines(), ["src/preface.md", "src/ch02-a-tour-of-cocovm.md", "src/glossary.md"])


if __name__ == "__main__":
    unittest.main()
