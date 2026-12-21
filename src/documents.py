"""Each chunk belongs to exactly one physical PDF page."""

import hashlib
import pymupdf

OVERLAP = 20


def chunks(text, size=110, overlap=OVERLAP):
    if not 0 <= overlap < size:
        raise ValueError("Overlap must be smaller than chunk size.")
    words = text.split()
    for start in range(0, len(words), size - overlap):
        yield " ".join(words[start : start + size])
        if start + size >= len(words):
            break


def extract(name, data):
    digest = hashlib.sha256(data).hexdigest()
    records = []
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        if pdf.needs_pass:
            raise ValueError("Remove the PDF password first.")
        for page in pdf:
            for i, text in enumerate(chunks(page.get_text(sort=True))):
                records.append(
                    dict(
                        source=name,
                        page=page.number + 1,
                        text=text,
                        digest=digest,
                        part=i,
                    )
                )
    if not records:
        raise ValueError("No selectable text. Run OCR on scanned pages first.")
    return records
