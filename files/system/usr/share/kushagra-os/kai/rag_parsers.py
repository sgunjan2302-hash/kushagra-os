#!/usr/bin/env python3
"""Document parsing and Hindi/English chunking helpers for Kushagra OS K-AI RAG.

Supports:
- PDF parsing via pypdfium2 (Apache/BSD) + pdfplumber (MIT), with automatic
  Tesseract (hin+eng) OCR fallback for scanned PDFs and legacy WinAnsi-encoded
  Devanagari fonts.
- DOCX parsing via python-docx (MIT) with page-break tracking.
- Direct UTF-8 parsing for .md, .txt, .rst, .org, .py, and .json files.
"""

from __future__ import annotations

import glob
import os
import re
import shutil
import site
import subprocess
import tempfile
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path


def ensure_rag_venv_on_path() -> list[str]:
    """Attach /usr/lib/kushagra-rag-venv site-packages if present on the host."""
    added: list[str] = []
    for sp in sorted(glob.glob("/usr/lib*/kushagra-rag-venv/lib*/python*/site-packages")):
        if os.path.isdir(sp):
            site.addsitedir(sp)
            added.append(sp)
    return added


ensure_rag_venv_on_path()

SUPPORTED_TEXT_EXTENSIONS = frozenset({".md", ".txt", ".rst", ".org", ".py", ".json"})
SUPPORTED_EXTENSIONS = frozenset({".pdf", ".docx", *SUPPORTED_TEXT_EXTENSIONS})

# Common typographic symbols legitimate in clean English/Hindi/technical PDFs
_ALLOWED_TYP_CHARS = frozenset("°±×÷©®™§¶•–—‘’“”…€₹£¥¢†‡‰′″№")

# Intra-word ASCII punctuation often seen in legacy WinAnsi Devanagari fonts (e.g. Kruti Dev: dk;kZy;)
_INTRA_WORD_PUNCT_RE = re.compile(r"[A-Za-z][;:'\"\\/.,~^*+=|{}<>\[\]@#$%&][A-Za-z]")


@dataclass
class PageContent:
    """Extracted text content associated with a 1-indexed document page."""

    page_num: int
    text: str
    used_ocr: bool = False
    ocr_reason: str = ""


@dataclass
class ParsedDocument:
    """Structured parse output for a single user document."""

    path: str
    title: str
    parser: str
    pages: list[PageContent] = field(default_factory=list)
    ocr_pages: int = 0
    warnings: list[str] = field(default_factory=list)


@dataclass
class ChunkRecord:
    """Deterministic text chunk tied to its originating page number."""

    chunk_idx: int
    page_num: int
    text: str
    token_count: int


def _shred_file(path: Path) -> None:
    """Overwrite transient file contents with zeroes and unlink."""
    try:
        if not path.exists() or not path.is_file() or path.is_symlink():
            return
        size = path.stat().st_size
        if size > 0:
            chunk = b"\x00" * min(size, 65536)
            with open(path, "r+b", buffering=0) as fp:
                remaining = size
                while remaining > 0:
                    n = min(remaining, len(chunk))
                    fp.write(chunk[:n])
                    remaining -= n
                fp.flush()
                os.fsync(fp.fileno())
        path.unlink(missing_ok=True)
    except OSError:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


def normalize_extracted_text(text: str) -> str:
    """Normalize line endings, drop NUL/replacement noise, and collapse excess blank lines."""
    if not text:
        return ""
    cleaned = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    cleaned = unicodedata.normalize("NFC", cleaned)
    lines = [line.rstrip() for line in cleaned.split("\n")]
    out_lines: list[str] = []
    blank_streak = 0
    for line in lines:
        if not line.strip():
            blank_streak += 1
            if blank_streak <= 1:
                out_lines.append("")
        else:
            blank_streak = 0
            out_lines.append(line)
    return "\n".join(out_lines).strip()


def detect_pdf_text_issue(text: str, *, has_images: bool = False) -> tuple[bool, str]:
    """Detect scanned/empty PDFs and legacy WinAnsi/CMap Devanagari garbling.

    Returns (needs_ocr, reason).
    """
    if not text or not text.strip():
        return True, "empty_text"

    non_ws = "".join(ch for ch in text if not ch.isspace())
    if not non_ws:
        return True, "empty_text"

    total = len(non_ws)
    if total < 20 and has_images:
        return True, "sparse_image_page"
    if total < 8:
        return True, "minimal_text"

    pua_or_repl = 0
    ctrl_noise = 0
    devanagari = 0
    devanagari_marks = 0
    latin_ext_noise = 0
    ascii_letters = 0

    for ch in non_ws:
        code = ord(ch)
        if ch == "\ufffd" or 0xE000 <= code <= 0xF8FF:
            pua_or_repl += 1
        elif code < 0x20 or (0x7F <= code <= 0x9F):
            ctrl_noise += 1
        elif 0x0900 <= code <= 0x097F:
            devanagari += 1
            if unicodedata.category(ch).startswith("M"):
                devanagari_marks += 1
        elif "A" <= ch <= "Z" or "a" <= ch <= "z":
            ascii_letters += 1
        elif 0x00A0 <= code <= 0x024F and ch not in _ALLOWED_TYP_CHARS:
            latin_ext_noise += 1

    if pua_or_repl >= 5 or (pua_or_repl + ctrl_noise) / total > 0.04:
        return True, "pua_or_control_garble"

    # Mojibake / broken WinAnsiEncoding without clean Unicode Devanagari
    if devanagari == 0:
        if latin_ext_noise >= 4 and (latin_ext_noise / total) > 0.06:
            return True, "winansi_mojibake_garble"

        # Legacy Devanagari glyph-mapped fonts (Kruti Dev / Chanakya / Shusha) inject
        # punctuation inside ASCII letter sequences without clean Unicode Devanagari.
        words = [w for w in text.split() if len(w) >= 3]
        if len(words) >= 6:
            intra_hits = sum(1 for w in words if _INTRA_WORD_PUNCT_RE.search(w))
            if intra_hits >= 3 and (intra_hits / len(words)) >= 0.12 and ascii_letters / total > 0.45:
                return True, "legacy_font_winansi_garble"

    # Orphaned Devanagari combining matras with almost no base Devanagari characters
    if devanagari >= 10 and (devanagari_marks / devanagari) > 0.72:
        return True, "broken_devanagari_cmap"

    return False, ""


def run_tesseract_ocr_image(pil_img: object) -> tuple[str, str]:
    """Run Tesseract OCR (hin+eng with eng fallback) on a PIL image without shell=True."""
    tesseract = shutil.which("tesseract")
    if not tesseract:
        return "", "tesseract_missing"

    tmpdir = Path(tempfile.mkdtemp(prefix="k-ai-rag-ocr-"))
    try:
        os.chmod(tmpdir, 0o700)
        img_path = tmpdir / "page.png"
        pil_img.save(img_path, format="PNG")  # type: ignore[attr-defined]
        os.chmod(img_path, 0o600)

        for lang in ("hin+eng", "eng"):
            try:
                proc = subprocess.run(
                    [tesseract, str(img_path), "stdout", "-l", lang],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
            except (OSError, subprocess.SubprocessError):
                continue

            if proc.returncode == 0 and proc.stdout and proc.stdout.strip():
                return normalize_extracted_text(proc.stdout), f"ocr:{lang}"

        return "", "ocr_empty"
    finally:
        for item in tmpdir.glob("*"):
            if item.is_file():
                _shred_file(item)
        shutil.rmtree(tmpdir, ignore_errors=True)


def _extract_pdfplumber_page_text(plumber_page: object) -> str:
    """Extract clean text (and tables if sparse) from a single pdfplumber page."""
    try:
        txt = plumber_page.extract_text() or ""  # type: ignore[attr-defined]
    except Exception:
        txt = ""

    txt = normalize_extracted_text(txt)
    if txt:
        return txt

    try:
        tables = plumber_page.extract_tables() or []  # type: ignore[attr-defined]
    except Exception:
        tables = []

    rows: list[str] = []
    for tbl in tables:
        for row in tbl or []:
            cells = [str(c).strip() for c in (row or []) if c is not None and str(c).strip()]
            if cells:
                rows.append(" | ".join(cells))
    return normalize_extracted_text("\n".join(rows))


def _page_has_images(plumber_page: object | None, pdfium_page: object) -> bool:
    """Best-effort check whether a PDF page contains raster image objects."""
    if plumber_page is not None:
        try:
            if getattr(plumber_page, "images", None):
                return True
        except Exception:
            pass
    try:
        for obj in pdfium_page.get_objects():  # type: ignore[attr-defined]
            # FPDF_PAGEOBJ_IMAGE == 3 in PDFium
            if getattr(obj, "type", None) == 3:
                return True
    except Exception:
        pass
    return False


def parse_pdf(
    path: Path,
    *,
    ocr_enabled: bool = True,
    max_pages: int = 500,
) -> ParsedDocument:
    """Parse a PDF page-by-page using pypdfium2 + pdfplumber + Tesseract OCR fallback."""
    ensure_rag_venv_on_path()
    import pdfplumber  # type: ignore[import-not-found]
    import pypdfium2 as pdfium  # type: ignore[import-not-found]

    doc_title = path.stem.replace("_", " ").replace("-", " ").strip() or path.name
    pages: list[PageContent] = []
    warnings: list[str] = []
    ocr_pages = 0

    try:
        pdf_doc = pdfium.PdfDocument(str(path))
    except Exception as exc:
        return ParsedDocument(
            path=str(path),
            title=doc_title,
            parser="pypdfium2+pdfplumber",
            pages=[],
            ocr_pages=0,
            warnings=[f"pdf_open_error: {exc}"],
        )
    plumber_doc = None
    try:
        try:
            meta = pdf_doc.get_metadata_dict(skip_empty=True)
            if isinstance(meta, dict) and str(meta.get("Title") or "").strip():
                doc_title = str(meta["Title"]).strip()
        except Exception:
            pass

        try:
            plumber_doc = pdfplumber.open(str(path))
        except Exception as exc:
            warnings.append(f"pdfplumber_open_warning: {exc}")
            plumber_doc = None

        total_pages = len(pdf_doc)
        if total_pages > max_pages:
            warnings.append(f"truncated_pages: {total_pages} > {max_pages}")
        page_limit = min(total_pages, max_pages)

        for idx in range(page_limit):
            page_num = idx + 1
            page = pdf_doc[idx]
            textpage = None
            plumber_page = (
                plumber_doc.pages[idx]
                if plumber_doc is not None and idx < len(plumber_doc.pages)
                else None
            )
            try:
                textpage = page.get_textpage()
                raw_pdfium = textpage.get_text_bounded() or ""
            except Exception:
                raw_pdfium = ""
            finally:
                if textpage is not None:
                    try:
                        textpage.close()
                    except Exception:
                        pass

            text_pdfium = normalize_extracted_text(raw_pdfium)
            has_imgs = _page_has_images(plumber_page, page)

            issue_pdfium, reason_pdfium = detect_pdf_text_issue(text_pdfium, has_images=has_imgs)
            chosen_text = text_pdfium
            used_ocr = False
            ocr_reason = ""

            # Consult pdfplumber if PDFium output is empty/garbled
            if issue_pdfium and plumber_page is not None:
                text_plumber = _extract_pdfplumber_page_text(plumber_page)
                if text_plumber:
                    issue_plumber, reason_plumber = detect_pdf_text_issue(
                        text_plumber, has_images=has_imgs
                    )
                    if not issue_plumber or len(text_plumber) > len(text_pdfium) * 1.25:
                        chosen_text = text_plumber
                        issue_pdfium, reason_pdfium = issue_plumber, reason_plumber

            # Automatic Tesseract hin+eng OCR fallback when scanned or garbled
            if issue_pdfium and ocr_enabled:
                pil_img = None
                bitmap = None
                try:
                    bitmap = page.render(scale=2.0)
                    pil_img = bitmap.to_pil()
                    ocr_text, ocr_status = run_tesseract_ocr_image(pil_img)
                    if ocr_text:
                        chosen_text = ocr_text
                        used_ocr = True
                        ocr_reason = reason_pdfium
                        ocr_pages += 1
                    elif ocr_status != "ocr_empty":
                        warnings.append(f"page_{page_num}_{ocr_status}")
                except Exception as exc:
                    warnings.append(f"page_{page_num}_ocr_error: {exc}")
                finally:
                    if pil_img is not None:
                        try:
                            pil_img.close()
                        except Exception:
                            pass
                    if bitmap is not None and hasattr(bitmap, "close"):
                        try:
                            bitmap.close()
                        except Exception:
                            pass

            if chosen_text:
                pages.append(
                    PageContent(
                        page_num=page_num,
                        text=chosen_text,
                        used_ocr=used_ocr,
                        ocr_reason=ocr_reason,
                    )
                )

            try:
                page.close()
            except Exception:
                pass
    finally:
        if plumber_doc is not None:
            try:
                plumber_doc.close()
            except Exception:
                pass
        try:
            pdf_doc.close()
        except Exception:
            pass

    return ParsedDocument(
        path=str(path),
        title=doc_title,
        parser="pypdfium2+pdfplumber+tesseract" if ocr_pages > 0 else "pypdfium2+pdfplumber",
        pages=pages,
        ocr_pages=ocr_pages,
        warnings=warnings,
    )


def parse_docx(path: Path) -> ParsedDocument:
    """Parse a .docx document via python-docx while tracking explicit page breaks."""
    ensure_rag_venv_on_path()
    import docx  # type: ignore[import-not-found]
    from docx.oxml.ns import qn  # type: ignore[import-not-found]

    document = docx.Document(str(path))
    title = ""
    try:
        title = (document.core_properties.title or "").strip()
    except Exception:
        title = ""
    if not title:
        title = path.stem.replace("_", " ").replace("-", " ").strip() or path.name

    page_buckets: dict[int, list[str]] = {1: []}
    current_page = 1

    para_map = {p._element: p for p in document.paragraphs}
    tbl_map = {t._element: t for t in document.tables}

    for child in document.element.body:
        tag = child.tag
        if tag == qn("w:p"):
            para = para_map.get(child)
            # Check explicit page break elements inside paragraph XML
            has_break = False
            for br in child.iter(qn("w:br")):
                if br.get(qn("w:type")) == "page":
                    has_break = True
                    break
            if not has_break and any(True for _ in child.iter(qn("w:lastRenderedPageBreak"))):
                has_break = True

            txt = (para.text if para is not None else "").strip()
            if has_break and page_buckets.get(current_page):
                current_page += 1
                page_buckets.setdefault(current_page, [])
            if txt:
                page_buckets.setdefault(current_page, []).append(txt)
        elif tag == qn("w:tbl"):
            tbl = tbl_map.get(child)
            if tbl is not None:
                for row in tbl.rows:
                    seen_tcs: set[int] = set()
                    cells: list[str] = []
                    for c in row.cells:
                        tc_id = id(c._tc)
                        if tc_id in seen_tcs:
                            continue
                        seen_tcs.add(tc_id)
                        cell_txt = c.text.strip().replace("\n", " ")
                        if cell_txt:
                            cells.append(cell_txt)
                    if cells:
                        page_buckets.setdefault(current_page, []).append(" | ".join(cells))

    pages: list[PageContent] = []
    for pnum in sorted(page_buckets.keys()):
        joined = normalize_extracted_text("\n".join(page_buckets[pnum]))
        if joined:
            pages.append(PageContent(page_num=pnum, text=joined))

    return ParsedDocument(
        path=str(path),
        title=title,
        parser="python-docx",
        pages=pages,
        ocr_pages=0,
    )


def parse_text_file(path: Path) -> ParsedDocument:
    """Parse UTF-8 plaintext/markdown/code files cleanly while rejecting binary blobs."""
    raw_bytes = path.read_bytes()
    if b"\x00" in raw_bytes[:8192]:
        return ParsedDocument(
            path=str(path),
            title=path.name,
            parser="utf8-text",
            pages=[],
            warnings=["binary_nul_skipped"],
        )

    text = raw_bytes.decode("utf-8-sig", errors="replace")
    normalized = normalize_extracted_text(text)

    title = path.stem.replace("_", " ").replace("-", " ").strip() or path.name
    if path.suffix.lower() in (".md", ".rst", ".org"):
        for line in normalized.splitlines():
            s = line.strip()
            if s.startswith("#"):
                candidate = s.lstrip("#").strip()
                if candidate:
                    title = candidate[:160]
                    break

    pages = [PageContent(page_num=1, text=normalized)] if normalized else []
    return ParsedDocument(
        path=str(path),
        title=title,
        parser="utf8-text",
        pages=pages,
        ocr_pages=0,
    )


def parse_document(path: Path, *, ocr_enabled: bool = True) -> ParsedDocument:
    """Dispatch document parsing based on lowercase file suffix."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return parse_pdf(path, ocr_enabled=ocr_enabled)
    if suffix == ".docx":
        return parse_docx(path)
    if suffix in SUPPORTED_TEXT_EXTENSIONS:
        return parse_text_file(path)
    raise ValueError(f"Unsupported document extension: {suffix}")


def _adjust_unicode_boundary(text: str, pos: int, *, min_pos: int = 0) -> int:
    """Avoid splitting inside Unicode combining marks (e.g. Devanagari matras/virama)."""
    n = len(text)
    if pos <= min_pos or pos >= n:
        return max(min_pos, min(pos, n))
    while pos > min_pos and unicodedata.category(text[pos]).startswith("M"):
        pos -= 1
    return max(min_pos, pos)


def _find_clean_split(text: str, start: int, target_end: int) -> int:
    """Find a natural paragraph, sentence (including Devanagari danda), or space split."""
    n = len(text)
    if target_end >= n:
        return n

    window_start = start + max(1, int((target_end - start) * 0.55))
    segment = text[window_start:target_end]

    for sep in ("\n\n", "\n", "। ", "॥ ", ". ", "? ", "! ", " "):
        idx = segment.rfind(sep)
        if idx != -1:
            candidate = window_start + idx + len(sep)
            return _adjust_unicode_boundary(text, candidate, min_pos=start + 1)

    return _adjust_unicode_boundary(text, target_end, min_pos=start + 1)


def chunk_pages(
    pages: list[PageContent],
    *,
    chunk_chars: int = 1200,
    overlap_chars: int = 180,
) -> list[ChunkRecord]:
    """Chunk extracted page contents into page-cited, Devanagari-safe segments."""
    chunks: list[ChunkRecord] = []
    chunk_idx = 0

    max_chars = max(200, int(chunk_chars))
    overlap = max(0, min(int(overlap_chars), max_chars // 2))

    for page in pages:
        text = page.text.strip()
        if not text:
            continue

        n = len(text)
        start = 0
        while start < n:
            raw_end = min(n, start + max_chars)
            end = _find_clean_split(text, start, raw_end)
            if end <= start:
                end = min(n, start + max_chars)
                end = _adjust_unicode_boundary(text, end, min_pos=start + 1)
                if end <= start:
                    end = min(n, start + max_chars)

            piece = text[start:end].strip()
            if piece:
                tok_count = max(1, len(piece.split()))
                chunks.append(
                    ChunkRecord(
                        chunk_idx=chunk_idx,
                        page_num=page.page_num,
                        text=piece,
                        token_count=tok_count,
                    )
                )
                chunk_idx += 1

            if end >= n:
                break

            next_start = max(start + 1, end - overlap)
            next_start = _adjust_unicode_boundary(text, next_start, min_pos=start + 1)
            # Snap forward to word start if in the middle of an ASCII/Devanagari word
            if 0 < next_start < n and not text[next_start - 1].isspace():
                ws = text.find(" ", next_start, min(n, next_start + 40))
                if ws != -1 and ws + 1 < n:
                    next_start = ws + 1
            start = next_start

    return chunks
