"""
demo_pipeline.py — Demonstrates the full Document Cleaning Pipeline
without requiring PDF/Word files (uses the text/HTML samples).
Run:
    pip install -r requirements.txt
    python src/generate_samples.py    # create sample docs
    python src/demo_pipeline.py       # run the pipeline demo
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from document_cleaner import (
    TextCleaner,
    HierarchicalChunker,
    HTMLParser,
    DocumentCleaningPipeline,
)


def demo_text_cleaner():
    print("\n" + "=" * 60)
    print("DEMO 1: TextCleaner")
    print("=" * 60)

    dirty = """\
Annual Report 2023
Page 1 of 45
CONFIDENTIAL

This report sum-
marises the finan-
cial performance.

Revenue grew by 18%.
It was driven by
demand in key markets.


Too many blank lines above.
"""
    cleaner = TextCleaner()
    clean = cleaner.clean(dirty)
    print("BEFORE:")
    print(repr(dirty[:200]))
    print("\nAFTER:")
    print(repr(clean[:200]))


def demo_chunker():
    print("\n" + "=" * 60)
    print("DEMO 2: HierarchicalChunker")
    print("=" * 60)

    text = """\
# Executive Summary

Acme Corporation reported strong results in FY2023. Revenue grew 18 % to $4.2 billion.
Net income rose 22 % to $620 million, with EBITDA margin holding at 28.4 %.

## Revenue Breakdown

North America contributed $1.89 billion, up 22.7 % year-over-year. Europe delivered
$1.12 billion (+14.3 %) and Asia-Pacific grew the fastest at $890 million (+25.4 %).
Rest of World contracted 9.1 % to $300 million due to macroeconomic headwinds.

## Risk Factors

Regulatory risk from evolving data-privacy laws in the EU remains the primary concern.
Foreign-exchange risk affects approximately 45 % of total revenue. Competitive pressure
from three new enterprise entrants may compress margins in FY2024.

## Outlook

Management guides FY2024 revenue growth of 12–15 % with EBITDA margin stable at 27–29 %.
Capital expenditure is forecast at $180 million, primarily for data-centre expansion.
"""

    chunker = HierarchicalChunker(max_chunk_tokens=200, overlap_tokens=30)
    chunks = chunker.chunk(text, "annual_report.txt", "txt")

    print(f"Input length: {len(text)} chars")
    print(f"Chunks produced: {len(chunks)}\n")
    for c in chunks:
        m = c.metadata
        print(f"  Chunk {m.chunk_index}  |  section='{m.section_title}'  "
              f"level={m.section_level}  words={m.word_count}  id={m.chunk_id[:8]}…")
        print(f"    Preview: {c.text[:80].strip()!r}…")
        print()


def demo_html_parser():
    print("\n" + "=" * 60)
    print("DEMO 3: HTMLParser")
    print("=" * 60)

    html_path = Path("sample_docs/product_manual.html")
    if not html_path.exists():
        print("sample_docs/product_manual.html not found — run generate_samples.py first")
        return

    try:
        parser = HTMLParser()
        text, tables = parser.extract(str(html_path))
        print(f"Extracted {len(text)} chars, {len(tables)} table(s)")
        print("\nFirst 400 chars of extracted text:")
        print(text[:400])
        if tables:
            print(f"\nTable 1 markdown preview:\n{tables[0]['markdown']}")
    except ImportError as e:
        print(f"Dependency missing: {e}")


def demo_full_pipeline():
    print("\n" + "=" * 60)
    print("DEMO 4: Full Pipeline on HTML file")
    print("=" * 60)

    html_path = Path("sample_docs/product_manual.html")
    if not html_path.exists():
        print("Run generate_samples.py first")
        return

    try:
        pipeline = DocumentCleaningPipeline(
            max_chunk_tokens=300,
            overlap_tokens=40,
            output_dir="output",
        )
        chunks = pipeline.process(str(html_path))

        print(f"\nTotal chunks: {len(chunks)}")
        out_file = Path("output/product_manual_chunks.jsonl")
        if out_file.exists():
            print(f"Output saved to: {out_file}")
            with open(out_file) as f:
                first = json.loads(f.readline())
            print("\nSample chunk JSON:")
            print(json.dumps(first, indent=2)[:600] + "\n  ...")
    except ImportError as e:
        print(f"Dependency missing: {e}")

    # Also show what a plain-text file produces (no external deps)
    print("\n--- Processing plain-text (simulated PDF extraction) ---")
    txt_path = Path("sample_docs/annual_report.txt")
    if txt_path.exists():
        # Treat as raw text — read and chunk directly
        from document_cleaner import TextCleaner, HierarchicalChunker
        raw = txt_path.read_text(encoding="utf-8")
        cleaned = TextCleaner().clean(raw)
        chunks2 = HierarchicalChunker(max_chunk_tokens=300).chunk(
            cleaned, txt_path.name, "txt"
        )
        print(f"annual_report.txt  →  {len(chunks2)} chunks")
        for c in chunks2:
            print(f"  [{c.metadata.chunk_index}] '{c.metadata.section_title}' "
                  f"— {c.metadata.word_count} words")


if __name__ == "__main__":
    demo_text_cleaner()
    demo_chunker()
    demo_html_parser()
    demo_full_pipeline()
    print("\n✅  All demos completed.")
