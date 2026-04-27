# Document Cleaning Pipeline for RAG Systems

A production-ready document processing pipeline that converts **PDF, Word (.docx), and HTML** files into clean, structured, metadata-tagged chunks ready for vector database ingestion.

## Features

| Feature | Details |
|---|---|
| PDF parsing | Native text (PyMuPDF) + automatic OCR fallback for scanned pages |
| Table extraction | Structured markdown + JSON, preserving all cells |
| Word (.docx) | Heading-aware extraction, table parsing |
| HTML | Removes nav/footer/ads, preserves semantic structure |
| Text cleaning | Fixes hyphenated line-breaks, removes headers/footers, normalises unicode |
| Chunking | **Hierarchical** — respects document headings, no mid-sentence cuts |
| Overlap | Configurable token overlap between chunks for context continuity |
| Metadata | Source file, section title, section level, page number, chunk ID, word count |
| Output | JSONL (one chunk per line) + separate JSON for tables |

## Quick Start

```bash
# 1. Clone and install
git clone <your-repo>
cd project1-doc-cleaning
pip install -r requirements.txt

# 2. Generate sample documents
python src/generate_samples.py

# 3. Run the full demo (no PDF/Word needed — uses HTML + text samples)
python src/demo_pipeline.py

# 4. Process your own files
python src/document_cleaner.py path/to/your/document.pdf
python src/document_cleaner.py path/to/folder/with/docs/
```

## Output Format

Each chunk in the output JSONL looks like:

```json
{
  "text": "The API Gateway handles TLS termination and JWT validation...",
  "metadata": {
    "source_file": "api_spec.docx",
    "file_type": "docx",
    "section_title": "Architecture Overview",
    "section_level": 2,
    "chunk_index": 0,
    "total_chunks": 8,
    "chunk_id": "a3f9b2c1...",
    "page_number": null,
    "has_table": true,
    "word_count": 87,
    "char_count": 512,
    "extraction_method": "docx",
    "created_at": "2024-03-15T10:30:00"
  },
  "table_data": null
}
```

## Chunking Strategy

This pipeline uses **hierarchical chunking** instead of naive fixed-size splits:

1. Split on markdown/detected headings → preserve section boundaries
2. Within each section, split on paragraph breaks
3. Never cut mid-sentence (checks for sentence-ending punctuation)
4. Add configurable overlap (default: 50 tokens) for context continuity

This preserves semantic coherence and enables accurate source attribution.

## Architecture

```
Raw File
   │
   ├─ PDF  → PyMuPDF (native) or pytesseract (OCR fallback)
   │         + pdfplumber (tables)
   ├─ DOCX → python-docx (paragraphs + headings + tables)
   └─ HTML → BeautifulSoup (semantic tags, tables)
        │
        ▼
   TextCleaner
   (unicode, headers/footers, broken line-breaks, multi-column)
        │
        ▼
   HierarchicalChunker
   (heading splits → paragraph splits → overlap)
        │
        ▼
   Metadata Enrichment + chunk_id (MD5)
        │
        ▼
   JSONL output + tables JSON
```
