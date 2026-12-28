# Recipes for the CoCoVM book. `just` with no argument runs the checks.

set shell := ["bash", "-euo", "pipefail", "-c"]

default: check

# Build the HTML book into book/
build:
    mdbook build

# Serve the HTML book locally with live reload
serve:
    mdbook serve --open

# Validate SUMMARY.md against OUTLINE.md, chapter files, images and code fences
check:
    python3 tools/bookctl.py check

# Word counts and page estimates per chapter, against the plan
stats:
    python3 tools/bookctl.py stats

# Run the tool tests
test:
    python3 -m unittest discover -s tools -p '*_test.py'

# Build the PDF with pandoc (needs pandoc and the xelatex engine)
pdf:
    mkdir -p build
    python3 tools/bookctl.py sources | xargs pandoc \
        --from markdown-implicit_figures \
        --top-level-division=chapter \
        --toc --number-sections \
        --resource-path=src \
        --pdf-engine=xelatex \
        --metadata-file=pandoc/metadata.yaml \
        --output build/cocovm-book.pdf
