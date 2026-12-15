"""Best-effort plain-text extraction from project documents so Claude can read them.

Pure standard library: plain text (txt, md, csv, json), Word (.docx) and simple PDFs (text drawn
with Tj/TJ in uncompressed or Flate-compressed streams). Scanned PDFs and other formats return
`supported=False` with a reason instead of failing.
"""

import io
import re
import zipfile
import zlib
from dataclasses import dataclass
from xml.etree import ElementTree

TEXT_TYPES = ("text/", "application/json", "application/csv", "application/xml")
TEXT_EXTENSIONS = (".txt", ".md", ".csv", ".tsv", ".json", ".xml", ".html", ".htm")
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


@dataclass(frozen=True)
class Extracted:
    supported: bool
    text: str
    note: str | None = None


def kind_of(filename: str, content_type: str) -> str:
    name = filename.lower()
    ct = (content_type or "").lower()
    if ct == DOCX_TYPE or name.endswith(".docx"):
        return "docx"
    if ct == "application/pdf" or name.endswith(".pdf"):
        return "pdf"
    if ct.startswith(TEXT_TYPES) or name.endswith(TEXT_EXTENSIONS):
        return "text"
    return "other"


def extract_text(data: bytes, filename: str, content_type: str) -> Extracted:
    kind = kind_of(filename, content_type)
    try:
        if kind == "text":
            return Extracted(True, _decode(data))
        if kind == "docx":
            return Extracted(True, _docx(data))
        if kind == "pdf":
            text = _pdf(data)
            if not text.strip():
                return Extracted(False, "", "No extractable text (scanned or unusual PDF). Ask for a text copy.")
            return Extracted(True, text, "PDF text extraction is best effort; layout may be lost.")
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, zlib.error, ValueError) as exc:
        return Extracted(False, "", f"Could not read the {kind} file: {exc}")
    return Extracted(False, "", f"Text cannot be extracted from {content_type or 'this file type'}.")


def window(text: str, offset: int, max_chars: int) -> dict:
    """Page through long documents: returns the slice and where the next one starts."""
    offset = max(0, offset)
    chunk = text[offset:offset + max_chars]
    end = offset + len(chunk)
    return {"text": chunk, "offset": offset, "total_chars": len(text),
            "next_offset": end if end < len(text) else None}


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-16"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _docx(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        root = ElementTree.fromstring(z.read("word/document.xml"))
    paragraphs = []
    for p in root.iter(f"{_W}p"):
        parts = []
        for node in p.iter():
            if node.tag == f"{_W}t" and node.text:
                parts.append(node.text)
            elif node.tag == f"{_W}tab":
                parts.append("\t")
            elif node.tag in (f"{_W}br", f"{_W}cr"):
                parts.append("\n")
        paragraphs.append("".join(parts))
    return "\n".join(paragraphs).strip()


_STREAM = re.compile(rb"<<(.*?)>>\s*stream\r?\n(.*?)\r?\nendstream", re.S)
_TEXT_OP = re.compile(rb"\[(.*?)\]\s*TJ|\((.*?)(?<!\\)\)\s*Tj|(T\*|Td|TD|')", re.S)
_STRING = re.compile(rb"\(((?:\\.|[^\\)])*)\)", re.S)
_ESC = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f", b"(": b"(", b")": b")", b"\\": b"\\"}


def _unescape(s: bytes) -> bytes:
    out = bytearray()
    i = 0
    while i < len(s):
        c = s[i:i + 1]
        if c == b"\\" and i + 1 < len(s):
            nxt = s[i + 1:i + 2]
            if nxt in _ESC:
                out += _ESC[nxt]
                i += 2
                continue
            m = re.match(rb"[0-7]{1,3}", s[i + 1:i + 4])
            if m:
                out.append(int(m.group(0), 8) & 0xFF)
                i += 1 + len(m.group(0))
                continue
            i += 1
            continue
        out += c
        i += 1
    return bytes(out)


def _pdf(data: bytes) -> str:
    lines: list[str] = []
    for header, body in _STREAM.findall(data):
        if b"/FlateDecode" in header:
            try:
                body = zlib.decompress(body)
            except zlib.error:
                continue
        elif b"/Filter" in header:
            continue  # images and other encodings
        if b"Tj" not in body and b"TJ" not in body:
            continue
        current: list[str] = []
        for arr, single, newline in _TEXT_OP.findall(body):
            if newline:
                if current:
                    lines.append("".join(current))
                    current = []
                continue
            strings = _STRING.findall(arr) if arr else [single]
            current.append("".join(_unescape(s).decode("latin-1") for s in strings))
        if current:
            lines.append("".join(current))
    return "\n".join(line for line in lines if line.strip())
