"""PDFs made of text, for the tests of what reads them."""

from collections.abc import Sequence


def pdf(*pages: Sequence[str]) -> bytes:
    """A PDF of one text line per string, a page per sequence; a page of none has no text. A bullet
    reads as U+F0B7, as one of the Symbol font does."""
    streams: list[bytes] = [
        b"BT /F1 12 Tf 14 TL 72 720 Td "
        + b" T* ".join(b"(" + line.encode("cp1252") + b") Tj" for line in lines)
        + b" ET"
        if lines
        else b""
        for lines in pages
    ]
    return drawn(*streams)


def drawn(*streams: bytes) -> bytes:
    """A PDF of a page per content stream, with the font ``F1`` and, for bold, ``F2``.

    A double dagger reads as a double arrow, ``⇒``, which neither font has.
    """
    kids: str = " ".join(f"{4 + 2 * n} 0 R" for n in range(len(streams)))
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(streams)} >>".encode(),
        (
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding "
            b"<< /BaseEncoding /WinAnsiEncoding "
            b"/Differences [135 /arrowdblright 149 /uniF0B7] >> >>"
        ),
    ]
    for n, stream in enumerate(streams):
        objects += [
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {5 + 2 * n} 0 R "
            "/Resources << /Font << /F1 3 0 R /F2 << /Type /Font /Subtype /Type1 "
            "/BaseFont /Helvetica-Bold >> >> >> >>".encode(),
            f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream",
        ]
    body: bytes = b"%PDF-1.4\n"
    offsets: list[int] = []
    for n, held in enumerate(objects, 1):
        offsets.append(len(body))
        body += f"{n} 0 obj\n".encode() + held + b"\nendobj\n"
    xref: str = "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    return (
        body
        + (
            f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{xref}"
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(body)}\n%%EOF\n"
        ).encode()
    )
