"""Unit tests for document text extraction used by the connector."""

import io
import zipfile
import zlib

from app.mcp.documents.domain import extract_text, kind_of, window


def _docx(paragraphs: list[str]) -> bytes:
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    xml = f'<?xml version="1.0"?><w:document xmlns:w="{ns}"><w:body>{body}</w:body></w:document>'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", xml)
    return buf.getvalue()


def _pdf(content: bytes, compress: bool) -> bytes:
    body = zlib.compress(content) if compress else content
    filt = b"/Filter /FlateDecode " if compress else b""
    return (b"%PDF-1.4\n1 0 obj\n<< " + filt + b"/Length " + str(len(body)).encode() + b" >>\nstream\n"
            + body + b"\nendstream\nendobj\n%%EOF")


def test_kinds():
    assert kind_of("a.DOCX", "") == "docx"
    assert kind_of("x", "application/pdf") == "pdf"
    assert kind_of("notes.md", "application/octet-stream") == "text"
    assert kind_of("photo.jpg", "image/jpeg") == "other"


def test_plain_text_including_telugu():
    r = extract_text("నమస్కారం, hello".encode(), "n.txt", "text/plain")
    assert r.supported and r.text == "నమస్కారం, hello"


def test_docx_paragraphs():
    r = extract_text(_docx(["Brief", "Target: shop owners"]), "brief.docx", "")
    assert r.supported and r.text == "Brief\nTarget: shop owners"


def test_pdf_plain_and_compressed():
    content = b"BT /F1 12 Tf 72 712 Td (Hello \\(world\\)) Tj T* [(Second) -250 ( line)] TJ ET"
    for compress in (False, True):
        r = extract_text(_pdf(content, compress), "a.pdf", "application/pdf")
        assert r.supported, r.note
        assert r.text == "Hello (world)\nSecond line"


def test_unreadable_files_are_reported_not_raised():
    assert not extract_text(b"\x89PNG", "p.png", "image/png").supported
    r = extract_text(b"not a zip", "x.docx", "")
    assert not r.supported and "Could not read" in r.note
    assert not extract_text(_pdf(b"no text here", False), "s.pdf", "application/pdf").supported


def test_window_paging():
    w = window("abcdefghij", 0, 4)
    assert w["text"] == "abcd" and w["next_offset"] == 4 and w["total_chars"] == 10
    assert window("abcdefghij", 8, 4) == {"text": "ij", "offset": 8, "total_chars": 10, "next_offset": None}
