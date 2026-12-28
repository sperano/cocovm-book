# Emulating the Color Computer

*Inside CoCoVM: how the Tandy Color Computer works, chip by chip, and how to
build a virtual machine for it in Rust.*

This repository holds the manuscript of a book about
[CoCoVM](https://github.com/sperano/cocovm), the Tandy Color Computer 1, 2
and 3 emulator. The book is written for programmers, professional or
hobbyist, who want to understand how the CoCo works and how an emulator for
it is built, tested and shipped. It describes the emulator at a pinned
commit so that every listing can be checked against real code (see
[CLAUDE.md](CLAUDE.md) for the commit).

## Where things are

| Path | Contents |
|---|---|
| [`OUTLINE.md`](OUTLINE.md) | The detailed plan: every chapter with its sections, figures, listings and page budget |
| [`STYLE.md`](STYLE.md) | Voice, structure and formatting rules for the manuscript |
| [`src/SUMMARY.md`](src/SUMMARY.md) | The table of contents mdBook renders; unwritten chapters appear as drafts |
| `src/*.md` | One file per chapter, appendix and front-matter piece |
| `src/images/` | Figures (SVG) and screenshots (PNG) |
| `tools/` | `bookctl.py`, which checks the manuscript and reports its size |
| `pandoc/` | Metadata for the PDF build |

## Build

The HTML book is built with [mdBook](https://rust-lang.github.io/mdBook/)
(`cargo install mdbook`); the PDF with [pandoc](https://pandoc.org/) and
XeLaTeX. The recipes are in the `justfile`:

```sh
just check   # SUMMARY.md, OUTLINE.md, chapter files, images and code fences agree
just stats   # words and estimated pages per chapter, against the plan
just build   # HTML into book/
just serve   # HTML with live reload
just pdf     # build/cocovm-book.pdf
just test    # the tool's tests
```

## License

See [LICENSE](LICENSE). The emulator this book describes has its own
licenses, listed in its repository.
