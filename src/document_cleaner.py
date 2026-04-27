"""
Document Cleaning Pipeline for RAG Systems
Supports: PDF (native + scanned/OCR), Word (.docx), HTML
Author: Data Engineer Portfolio Project
"""

import re
import json
import hashlib
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime


# ──────────────────────────────────────────────
# Data Models
# ──────────────────────────────────────────────

@dataclass
class DocumentMetadata:
    source_file: str
    file_type: str
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    section_level: int = 0
    chunk_index: int = 0
    total_chunks: int = 0
    has_table: bool = False
    has_image: bool = False
    word_count: int = 0
    char_count: int = 0
    extraction_method: str = "native"   # native | ocr | html_parser
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    chunk_id: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class DocumentChunk:
    text: str
    metadata: DocumentMetadata
    table_data: Optional[list[dict]] = None   # structured table if present

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "metadata": self.metadata.to_dict(),
            "table_data": self.table_data,
        }


# ──────────────────────────────────────────────
# Text Cleaning Utilities
# ──────────────────────────────────────────────

class TextCleaner:
    """Normalises raw extracted text before chunking."""

    # Common header/footer patterns (page numbers, doc titles repeated on every page)
    HEADER_FOOTER_PATTERNS = [
        r"^\s*Page\s+\d+\s+of\s+\d+\s*$",
        r"^\s*\d+\s*$",                         # standalone page number
        r"^-\s*\d+\s*-$",                        # — 3 —
        r"(?i)^\s*(confidential|draft|internal use only)\s*$",
    ]

    def clean(self, raw_text: str) -> str:
        text = raw_text

        # 1. Normalise unicode whitespace & ligatures
        text = self._normalise_unicode(text)

        # 2. Remove headers / footers
        text = self._remove_header_footer_lines(text)

        # 3. Fix broken hyphenated words across line-breaks  (e.g. "pro-\ncess" → "process")
        text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)

        # 4. Collapse multiple blank lines to a single blank line
        text = re.sub(r"\n{3,}", "\n\n", text)

        # 5. Remove mid-sentence line breaks (common in multi-column PDFs)
        text = self._fix_multicolumn_linebreaks(text)

        # 6. Strip leading/trailing whitespace
        text = text.strip()

        return text

    # ── helpers ──────────────────────────────

    @staticmethod
    def _normalise_unicode(text: str) -> str:
        import unicodedata
        # Decompose then recompose to NFC; replace common ligatures
        text = unicodedata.normalize("NFC", text)
        ligatures = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl",
                     "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',
                     "\u2013": "-", "\u2014": "--"}
        for bad, good in ligatures.items():
            text = text.replace(bad, good)
        return text

    def _remove_header_footer_lines(self, text: str) -> str:
        lines = text.split("\n")
        cleaned = []
        for line in lines:
            if any(re.match(p, line) for p in self.HEADER_FOOTER_PATTERNS):
                continue
            cleaned.append(line)
        return "\n".join(cleaned)

    @staticmethod
    def _fix_multicolumn_linebreaks(text: str) -> str:
        """
        If a line doesn't end with sentence-ending punctuation AND
        the next line starts with a lowercase letter, they were
        probably one sentence split by a column break.
        """
        lines = text.split("\n")
        result = []
        i = 0
        while i < len(lines):
            line = lines[i]
            if (i + 1 < len(lines)
                    and line
                    and not re.search(r"[.!?:]\s*$", line)
                    and lines[i + 1]
                    and lines[i + 1][0].islower()):
                result.append(line + " " + lines[i + 1].lstrip())
                i += 2
            else:
                result.append(line)
                i += 1
        return "\n".join(result)


# ──────────────────────────────────────────────
# Chunking Strategy
# ──────────────────────────────────────────────

class HierarchicalChunker:
    """
    Respects document hierarchy: splits on headings first,
    then on paragraphs, never cutting mid-sentence.
    """

    HEADING_RE = re.compile(
        r"^(#{1,6})\s+(.+)$",          # Markdown headings
        re.MULTILINE
    )
    # Also detect ALL-CAPS short lines as headings (common in PDFs)
    ALLCAPS_HEADING_RE = re.compile(
        r"^([A-Z][A-Z\s]{3,60})$",
        re.MULTILINE
    )

    def __init__(
        self,
        max_chunk_tokens: int = 512,
        overlap_tokens: int = 50,
        avg_chars_per_token: float = 4.0,
    ):
        self.max_chars = int(max_chunk_tokens * avg_chars_per_token)
        self.overlap_chars = int(overlap_tokens * avg_chars_per_token)

    def chunk(self, text: str, source_file: str, file_type: str) -> list[DocumentChunk]:
        sections = self._split_into_sections(text)
        chunks: list[DocumentChunk] = []

        for section_title, section_level, section_text in sections:
            paragraphs = [p.strip() for p in re.split(r"\n\n+", section_text) if p.strip()]
            current_chunk_parts: list[str] = []
            current_len = 0
            chunk_index = 0

            for para in paragraphs:
                para_len = len(para)
                if current_len + para_len > self.max_chars and current_chunk_parts:
                    chunk_text = "\n\n".join(current_chunk_parts)
                    chunks.append(self._make_chunk(
                        chunk_text, source_file, file_type,
                        section_title, section_level, chunk_index
                    ))
                    chunk_index += 1
                    # overlap: keep last paragraph for context continuity
                    overlap_para = current_chunk_parts[-1] if current_chunk_parts else ""
                    current_chunk_parts = [overlap_para, para] if overlap_para else [para]
                    current_len = len(overlap_para) + para_len
                else:
                    current_chunk_parts.append(para)
                    current_len += para_len

            if current_chunk_parts:
                chunk_text = "\n\n".join(current_chunk_parts)
                chunks.append(self._make_chunk(
                    chunk_text, source_file, file_type,
                    section_title, section_level, chunk_index
                ))

        # Backfill total_chunks
        total = len(chunks)
        for i, c in enumerate(chunks):
            c.metadata.total_chunks = total
            c.metadata.chunk_index = i
            c.metadata.chunk_id = self._make_chunk_id(c)

        return chunks

    # ── helpers ──────────────────────────────

    def _split_into_sections(self, text: str) -> list[tuple[str, int, str]]:
        """Returns list of (title, level, body_text)."""
        sections = []
        parts = self.HEADING_RE.split(text)

        if len(parts) == 1:
            # No markdown headings — try ALL-CAPS headings
            return self._split_allcaps_sections(text)

        # parts = [pre_text, hashes, title, body, hashes, title, body, ...]
        if parts[0].strip():
            sections.append(("Introduction", 0, parts[0]))

        i = 1
        while i + 2 < len(parts):
            level = len(parts[i])
            title = parts[i + 1].strip()
            body = parts[i + 2]
            sections.append((title, level, body))
            i += 3

        return sections if sections else [("", 0, text)]

    def _split_allcaps_sections(self, text: str) -> list[tuple[str, int, str]]:
        sections = []
        parts = self.ALLCAPS_HEADING_RE.split(text)
        if len(parts) == 1:
            return [("", 0, text)]

        if parts[0].strip():
            sections.append(("Introduction", 0, parts[0]))
        for i in range(1, len(parts), 2):
            title = parts[i].strip()
            body = parts[i + 1] if i + 1 < len(parts) else ""
            sections.append((title, 1, body))
        return sections

    @staticmethod
    def _make_chunk(
        text: str, source_file: str, file_type: str,
        section_title: str, section_level: int, chunk_index: int
    ) -> DocumentChunk:
        meta = DocumentMetadata(
            source_file=source_file,
            file_type=file_type,
            section_title=section_title,
            section_level=section_level,
            chunk_index=chunk_index,
            word_count=len(text.split()),
            char_count=len(text),
        )
        return DocumentChunk(text=text, metadata=meta)

    @staticmethod
    def _make_chunk_id(chunk: DocumentChunk) -> str:
        payload = f"{chunk.metadata.source_file}::{chunk.metadata.chunk_index}::{chunk.text[:80]}"
        return hashlib.md5(payload.encode()).hexdigest()


# ──────────────────────────────────────────────
# PDF Parser
# ──────────────────────────────────────────────

class PDFParser:
    """
    Tries native text extraction first (PyMuPDF).
    Falls back to OCR (pytesseract) for scanned pages.
    """

    OCR_THRESHOLD = 50   # chars per page; below this → treat as scanned

    def extract(self, pdf_path: str) -> tuple[str, str]:
        """Returns (full_text, method_used)."""
        try:
            import fitz   # PyMuPDF
        except ImportError:
            raise ImportError("Install PyMuPDF:  pip install pymupdf")

        doc = fitz.open(pdf_path)
        pages_text = []
        method = "native"

        for page_num, page in enumerate(doc):
            native_text = page.get_text("text")
            if len(native_text.strip()) < self.OCR_THRESHOLD:
                # Scanned page — rasterise and OCR
                ocr_text = self._ocr_page(page)
                pages_text.append(f"\n<!-- page {page_num + 1} -->\n{ocr_text}")
                method = "ocr"
            else:
                pages_text.append(f"\n<!-- page {page_num + 1} -->\n{native_text}")

        doc.close()
        return "\n".join(pages_text), method

    @staticmethod
    def _ocr_page(page) -> str:
        try:
            import pytesseract
            from PIL import Image
            import io
        except ImportError:
            raise ImportError("Install OCR deps:  pip install pytesseract pillow")

        mat = page.get_pixmap(dpi=300)
        img = Image.open(io.BytesIO(mat.tobytes("png")))
        return pytesseract.image_to_string(img, config="--psm 6")

    def extract_tables(self, pdf_path: str) -> list[dict]:
        """Extract tables using pdfplumber, return as list of dicts."""
        try:
            import pdfplumber
        except ImportError:
            raise ImportError("Install pdfplumber:  pip install pdfplumber")

        tables = []
        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages):
                for table in page.extract_tables():
                    if not table:
                        continue
                    headers = [str(h).strip() if h else f"col_{i}"
                               for i, h in enumerate(table[0])]
                    rows = []
                    for row in table[1:]:
                        rows.append({
                            headers[i]: (str(cell).strip() if cell else "")
                            for i, cell in enumerate(row)
                        })
                    tables.append({
                        "page": page_num + 1,
                        "headers": headers,
                        "rows": rows,
                        "markdown": self._table_to_markdown(headers, rows),
                    })
        return tables

    @staticmethod
    def _table_to_markdown(headers: list[str], rows: list[dict]) -> str:
        lines = ["| " + " | ".join(headers) + " |",
                 "| " + " | ".join(["---"] * len(headers)) + " |"]
        for row in rows:
            lines.append("| " + " | ".join(str(row.get(h, "")) for h in headers) + " |")
        return "\n".join(lines)


# ──────────────────────────────────────────────
# Word (.docx) Parser
# ──────────────────────────────────────────────

class WordParser:
    """Extracts structured text + tables from .docx files."""

    def extract(self, docx_path: str) -> tuple[str, list[dict]]:
        """Returns (markdown_text, tables_list)."""
        try:
            from docx import Document
            from docx.oxml.ns import qn
        except ImportError:
            raise ImportError("Install python-docx:  pip install python-docx")

        doc = Document(docx_path)
        parts: list[str] = []
        tables: list[dict] = []

        for block in doc.element.body:
            tag = block.tag.split("}")[-1]

            if tag == "p":
                para = self._parse_paragraph(block, doc)
                if para:
                    parts.append(para)

            elif tag == "tbl":
                table_md, table_data = self._parse_table(block, doc)
                parts.append(table_md)
                tables.append(table_data)

        return "\n\n".join(parts), tables

    @staticmethod
    def _parse_paragraph(elem, doc) -> str:
        from docx import Document
        from docx.oxml.ns import qn

        # Determine heading level
        style_name = ""
        pPr = elem.find(qn("w:pPr"))
        if pPr is not None:
            pStyle = pPr.find(qn("w:pStyle"))
            if pStyle is not None:
                style_name = pStyle.get(qn("w:val"), "")

        text = "".join(
            node.text or ""
            for node in elem.iter(qn("w:t"))
        ).strip()

        if not text:
            return ""

        if style_name.lower().startswith("heading"):
            try:
                level = int(style_name[-1])
            except ValueError:
                level = 1
            prefix = "#" * level
            return f"{prefix} {text}"

        return text

    @staticmethod
    def _parse_table(elem, doc) -> tuple[str, dict]:
        from docx.oxml.ns import qn

        rows_data: list[list[str]] = []
        for row in elem.findall(qn("w:tr")):
            cells = []
            for cell in row.findall(qn("w:tc")):
                cell_text = " ".join(
                    t.text or "" for t in cell.iter(qn("w:t"))
                ).strip()
                cells.append(cell_text)
            if cells:
                rows_data.append(cells)

        if not rows_data:
            return "", {}

        headers = rows_data[0]
        body_rows = rows_data[1:]

        # Markdown table
        md_lines = ["| " + " | ".join(headers) + " |",
                    "| " + " | ".join(["---"] * len(headers)) + " |"]
        row_dicts = []
        for row in body_rows:
            padded = row + [""] * (len(headers) - len(row))
            md_lines.append("| " + " | ".join(padded[:len(headers)]) + " |")
            row_dicts.append({headers[i]: padded[i] for i in range(len(headers))})

        table_data = {"headers": headers, "rows": row_dicts, "markdown": "\n".join(md_lines)}
        return "\n".join(md_lines), table_data


# ──────────────────────────────────────────────
# HTML Parser
# ──────────────────────────────────────────────

class HTMLParser:
    """Converts HTML to clean markdown-like text, preserving tables."""

    def extract(self, html_path: str) -> tuple[str, list[dict]]:
        try:
            from bs4 import BeautifulSoup
        except ImportError:
            raise ImportError("Install beautifulsoup4:  pip install beautifulsoup4")

        with open(html_path, encoding="utf-8", errors="replace") as f:
            soup = BeautifulSoup(f.read(), "html.parser")

        # Remove scripts, styles, nav, ads
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        parts: list[str] = []
        tables: list[dict] = []

        for elem in soup.find_all(
            ["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "table", "pre", "code"]
        ):
            tag = elem.name

            if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                level = int(tag[1])
                parts.append("#" * level + " " + elem.get_text(strip=True))

            elif tag in ("p", "li"):
                text = elem.get_text(separator=" ", strip=True)
                if text:
                    parts.append(text)

            elif tag in ("pre", "code"):
                parts.append(f"```\n{elem.get_text()}\n```")

            elif tag == "table":
                md, data = self._parse_html_table(elem)
                parts.append(md)
                tables.append(data)

        return "\n\n".join(parts), tables

    @staticmethod
    def _parse_html_table(table_elem) -> tuple[str, dict]:
        rows: list[list[str]] = []
        for tr in table_elem.find_all("tr"):
            cells = [td.get_text(separator=" ", strip=True)
                     for td in tr.find_all(["th", "td"])]
            if cells:
                rows.append(cells)

        if not rows:
            return "", {}

        headers = rows[0]
        body = rows[1:]
        md_lines = ["| " + " | ".join(headers) + " |",
                    "| " + " | ".join(["---"] * len(headers)) + " |"]
        row_dicts = []
        for row in body:
            padded = row + [""] * (len(headers) - len(row))
            md_lines.append("| " + " | ".join(padded[:len(headers)]) + " |")
            row_dicts.append({headers[i]: padded[i] for i in range(len(headers))})

        return "\n".join(md_lines), {"headers": headers, "rows": row_dicts, "markdown": "\n".join(md_lines)}


# ──────────────────────────────────────────────
# Main Pipeline Orchestrator
# ──────────────────────────────────────────────

class DocumentCleaningPipeline:
    """
    End-to-end pipeline:
      raw file → extract → clean → chunk → metadata-tagged output
    """

    def __init__(
        self,
        max_chunk_tokens: int = 512,
        overlap_tokens: int = 50,
        output_dir: str = "output",
    ):
        self.cleaner = TextCleaner()
        self.chunker = HierarchicalChunker(max_chunk_tokens, overlap_tokens)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def process(self, file_path: str) -> list[DocumentChunk]:
        path = Path(file_path)
        suffix = path.suffix.lower()

        # 1. Extract raw text + tables
        if suffix == ".pdf":
            parser = PDFParser()
            raw_text, method = parser.extract(file_path)
            tables = parser.extract_tables(file_path)
        elif suffix in (".docx", ".doc"):
            parser = WordParser()
            raw_text, tables = parser.extract(file_path)
            method = "docx"
        elif suffix in (".html", ".htm"):
            parser = HTMLParser()
            raw_text, tables = parser.extract(file_path)
            method = "html_parser"
        else:
            raise ValueError(f"Unsupported file type: {suffix}")

        # 2. Clean text
        clean_text = self.cleaner.clean(raw_text)

        # 3. Hierarchical chunking
        chunks = self.chunker.chunk(clean_text, path.name, suffix.lstrip("."))

        # 4. Enrich metadata
        for chunk in chunks:
            chunk.metadata.extraction_method = method
            chunk.metadata.has_table = bool(tables)

        # 5. Save output
        out_path = self.output_dir / f"{path.stem}_chunks.jsonl"
        with open(out_path, "w", encoding="utf-8") as f:
            for chunk in chunks:
                f.write(json.dumps(chunk.to_dict(), ensure_ascii=False) + "\n")

        if tables:
            tables_path = self.output_dir / f"{path.stem}_tables.json"
            with open(tables_path, "w", encoding="utf-8") as f:
                json.dump(tables, f, indent=2, ensure_ascii=False)

        print(f"✅  {path.name}  →  {len(chunks)} chunks  (method: {method})")
        return chunks


# ──────────────────────────────────────────────
# CLI Entry-point
# ──────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage:  python document_cleaner.py <file_or_directory>")
        sys.exit(1)

    pipeline = DocumentCleaningPipeline(max_chunk_tokens=512, overlap_tokens=50)
    target = Path(sys.argv[1])

    if target.is_dir():
        files = list(target.glob("**/*.pdf")) + \
                list(target.glob("**/*.docx")) + \
                list(target.glob("**/*.html"))
        for f in files:
            pipeline.process(str(f))
    else:
        pipeline.process(str(target))
