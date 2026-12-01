"""Upload checks (US05, Section 7.3). Pure Python so it can be unit tested.

Allowed: PDF, DOCX, XLSX, PNG, JPG up to 10 MB. The file's first bytes must match its extension,
so a renamed .exe is rejected even if it is called report.pdf.
"""
import hashlib
import os
import uuid

MAX_BYTES = 10 * 1024 * 1024
SIGNATURES = {
    ".pdf": (b"%PDF",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".docx": (b"PK\x03\x04",),
    ".xlsx": (b"PK\x03\x04",),
}
MIME = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


class UploadRejected(ValueError):
    """Raised with a message that is safe to show to the user."""


def validate_upload(filename, size, head, max_bytes=MAX_BYTES):
    ext = os.path.splitext((filename or "").lower())[1]
    if ext not in SIGNATURES:
        raise UploadRejected("File type not allowed. Use PDF, DOCX, XLSX, PNG or JPG.")
    if size <= 0:
        raise UploadRejected("The file is empty.")
    if size > max_bytes:
        raise UploadRejected("The file is larger than 10 MB.")
    if not any(head.startswith(sig) for sig in SIGNATURES[ext]):
        raise UploadRejected("The file content does not match its file type.")
    return ext


def new_object_key():
    """Random key: the original file name is never used for storage."""
    return f"evidence/{uuid.uuid4().hex}"


def sha256_of_chunks(chunks):
    h = hashlib.sha256()
    for chunk in chunks:
        h.update(chunk)
    return h.hexdigest()
