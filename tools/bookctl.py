#!/usr/bin/env python3
"""Checks and statistics for the manuscript of *Emulating the Color Computer*.

Subcommands:

  check    SUMMARY.md, OUTLINE.md, chapter files, images and code fences agree.
  stats    Words, code lines, figures and estimated pages per chapter, against
           the pages planned in OUTLINE.md.
  sources  The existing chapter files in reading order, one per line, for the
           PDF build.

The manuscript layout the tool expects is described in CLAUDE.md.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SRC_DIR = "src"
SUMMARY_NAME = "SUMMARY.md"
OUTLINE_NAME = "OUTLINE.md"
IMAGES_DIR = "images"

# Size model: an O'Reilly-style page holds about this much of each kind.
WORDS_PER_PAGE = 400
CODE_LINES_PER_PAGE = 45
PAGES_PER_FIGURE = 0.4
# The owner's floor for the finished book.
MIN_BOOK_PAGES = 300

# `- [Title](file.md)` (numbered), `[Title](file.md)` (prefix or suffix);
# an empty link marks a draft chapter without a file.
SUMMARY_ENTRY = re.compile(r"^(?P<bullet>-\s+)?\[(?P<title>[^\]]+)\]\((?P<path>[^)]*)\)\s*$")
# Chapter headings in OUTLINE.md, in the fixed forms CLAUDE.md names.
OUTLINE_CHAPTER = re.compile(
    r"^### (?P<title>\d+\. .+|Preface|Glossary|Afterword: .+|Appendix [A-Z]\. .+)$"
)
CHAPTER_NUMBER = re.compile(r"^\d+\. ")
PLANNED_PAGES = re.compile(r"\*\*Planned:\*\* (?P<pages>\d+) pages")
IMAGE_LINK = re.compile(r"!\[[^\]]*\]\((?P<path>[^)\s]+)[^)]*\)")
FENCE = re.compile(r"^```(?P<info>.*)$")
WORD = re.compile(r"\w")


@dataclass(frozen=True)
class Entry:
    """One line of SUMMARY.md that names a chapter."""

    title: str
    path: str | None
    numbered: bool


@dataclass(frozen=True)
class ChapterStats:
    words: int
    code_lines: int
    figures: int

    @property
    def pages(self) -> float:
        return (
            self.words / WORDS_PER_PAGE
            + self.code_lines / CODE_LINES_PER_PAGE
            + self.figures * PAGES_PER_FIGURE
        )


def parse_summary(text: str) -> list[Entry]:
    """The chapter entries of SUMMARY.md in order; part titles and separators are skipped."""
    entries = []
    for line in text.splitlines():
        match = SUMMARY_ENTRY.match(line.strip())
        if match is None:
            continue
        path = match.group("path").strip() or None
        entries.append(Entry(match.group("title").strip(), path, match.group("bullet") is not None))
    return entries


def parse_outline(text: str) -> dict[str, int | None]:
    """Chapter title -> planned pages (None when the section has no Planned line).

    Titles are normalized to SUMMARY.md's form: the leading `N. ` of a
    numbered chapter is dropped; everything else is kept as written.
    """
    planned: dict[str, int | None] = {}
    current: str | None = None
    for line in text.splitlines():
        heading = OUTLINE_CHAPTER.match(line)
        if heading is not None:
            current = CHAPTER_NUMBER.sub("", heading.group("title")).strip()
            planned[current] = None
            continue
        if line.startswith("## ") or line.startswith("### "):
            current = None
            continue
        pages = PLANNED_PAGES.search(line)
        if pages is not None and current is not None:
            planned[current] = int(pages.group("pages"))
    return planned


def split_prose_and_code(text: str) -> tuple[list[str], list[str], list[str]]:
    """(prose lines, code lines, fence info strings) of a chapter file."""
    prose: list[str] = []
    code: list[str] = []
    infos: list[str] = []
    in_code = False
    for line in text.splitlines():
        fence = FENCE.match(line)
        if fence is not None:
            if not in_code:
                infos.append(fence.group("info").strip())
            in_code = not in_code
            continue
        (code if in_code else prose).append(line)
    return prose, code, infos


def chapter_stats(text: str) -> ChapterStats:
    prose, code, _ = split_prose_and_code(text)
    figures = sum(len(IMAGE_LINK.findall(line)) for line in prose)
    # Image links are figures, not prose: drop them before counting words.
    words = sum(1 for line in prose for token in IMAGE_LINK.sub("", line).split() if WORD.search(token))
    return ChapterStats(words, len(code), figures)


def rust_fence_errors(infos: list[str], name: str) -> list[str]:
    """A ```rust fence that mdbook test would compile is an error."""
    errors = []
    for info in infos:
        flags = [part.strip() for part in info.split(",")]
        if flags[0] == "rust" and not {"ignore", "noplayground"} & set(flags[1:]):
            errors.append(f"{name}: a ```rust fence must be ```rust,ignore")
    return errors


def image_errors(text: str, chapter: Path, src: Path) -> list[str]:
    errors = []
    for line in split_prose_and_code(text)[0]:
        for link in IMAGE_LINK.findall(line):
            if "://" in link:
                continue
            target = (chapter.parent / link).resolve()
            if not target.is_file():
                errors.append(f"{chapter.relative_to(src.parent)}: missing image {link}")
    return errors


def check_entries(entries: list[Entry], src: Path) -> list[str]:
    """Linked files exist; no chapter file is left out of SUMMARY.md."""
    errors = []
    linked: set[Path] = set()
    for entry in entries:
        if entry.path is None:
            continue
        target = src / entry.path
        linked.add(target.resolve())
        if not target.is_file():
            errors.append(f"{SUMMARY_NAME}: missing file {entry.path} for '{entry.title}'")
    for file in sorted(src.glob("*.md")):
        if file.name != SUMMARY_NAME and file.resolve() not in linked:
            errors.append(f"{file.relative_to(src.parent)}: not listed in {SUMMARY_NAME}")
    return errors


def check_outline(entries: list[Entry], planned: dict[str, int | None]) -> list[str]:
    """OUTLINE.md and SUMMARY.md name the same chapters, each with a page budget."""
    errors = []
    summary_titles = {entry.title for entry in entries}
    for title in sorted(summary_titles - planned.keys()):
        errors.append(f"{OUTLINE_NAME}: no chapter heading for '{title}'")
    for title in sorted(planned.keys() - summary_titles):
        errors.append(f"{SUMMARY_NAME}: no entry for outline chapter '{title}'")
    for title, pages in sorted(planned.items()):
        if pages is None:
            errors.append(f"{OUTLINE_NAME}: '{title}' has no **Planned:** N pages line")
    return errors


def check_chapters(entries: list[Entry], src: Path) -> list[str]:
    errors = []
    for entry in entries:
        if entry.path is None or not (src / entry.path).is_file():
            continue
        chapter = src / entry.path
        text = chapter.read_text(encoding="utf-8")
        errors.extend(rust_fence_errors(split_prose_and_code(text)[2], entry.path))
        errors.extend(image_errors(text, chapter, src))
    return errors


def load(root: Path) -> tuple[list[Entry], dict[str, int | None], Path]:
    src = root / SRC_DIR
    entries = parse_summary((src / SUMMARY_NAME).read_text(encoding="utf-8"))
    planned = parse_outline((root / OUTLINE_NAME).read_text(encoding="utf-8"))
    return entries, planned, src


def run_check(root: Path, out) -> int:
    entries, planned, src = load(root)
    errors = check_entries(entries, src) + check_outline(entries, planned) + check_chapters(entries, src)
    for error in errors:
        print(error, file=out)
    if errors:
        print(f"{len(errors)} problem(s)", file=out)
        return 1
    print("ok", file=out)
    return 0


def stats_rows(entries: list[Entry], planned: dict[str, int | None], src: Path) -> list[tuple]:
    rows = []
    for entry in entries:
        budget = planned.get(entry.title)
        if entry.path is not None and (src / entry.path).is_file():
            stats = chapter_stats((src / entry.path).read_text(encoding="utf-8"))
            rows.append((entry.title, "written", stats.words, stats.code_lines, stats.figures, stats.pages, budget))
        else:
            rows.append((entry.title, "draft", 0, 0, 0, 0.0, budget))
    return rows


def run_stats(root: Path, out) -> int:
    entries, planned, src = load(root)
    rows = stats_rows(entries, planned, src)
    width = max(len(row[0]) for row in rows) if rows else 10
    print(f"{'Chapter':<{width}}  {'Status':<7} {'Words':>6} {'Code':>5} {'Figs':>4} {'Pages':>6} {'Plan':>5}", file=out)
    for title, status, words, code, figures, pages, budget in rows:
        plan = "-" if budget is None else str(budget)
        print(f"{title:<{width}}  {status:<7} {words:>6} {code:>5} {figures:>4} {pages:>6.1f} {plan:>5}", file=out)
    written = sum(row[5] for row in rows)
    budget_total = sum(row[6] or 0 for row in rows)
    written_count = sum(1 for row in rows if row[1] == "written")
    print(file=out)
    print(f"{written_count} of {len(rows)} chapters written, about {written:.0f} pages", file=out)
    print(f"planned {budget_total} pages, floor {MIN_BOOK_PAGES}", file=out)
    return 0


def run_sources(root: Path, out) -> int:
    entries, _, src = load(root)
    for entry in entries:
        if entry.path is not None and (src / entry.path).is_file():
            print((src / entry.path).relative_to(root), file=out)
    return 0


def main(argv: list[str] | None = None, out=sys.stdout) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="repository root (default: the parent of this tool's directory)")
    parser.add_argument("command", choices=["check", "stats", "sources"])
    args = parser.parse_args(argv)
    commands = {"check": run_check, "stats": run_stats, "sources": run_sources}
    return commands[args.command](args.root, out)


if __name__ == "__main__":
    sys.exit(main())
