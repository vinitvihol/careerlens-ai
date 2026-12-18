import pymupdf


DEFAULT_MAX_PDF_PAGES = 30


class InvalidPDFError(Exception):
    """Raised when uploaded bytes are not a valid, readable, non-empty PDF."""


class ScannedPDFUnsupportedError(Exception):
    """Raised when a valid PDF contains no selectable text (OCR not supported)."""


def validate_pdf_bytes(content: bytes) -> None:
    """Validate that content is non-empty and has a valid PDF header."""
    if not content:
        raise InvalidPDFError("Uploaded file is empty.")
    if b"%PDF-" not in content[:1024]:
        raise InvalidPDFError("Uploaded file is not a valid PDF document.")


def extract_text_from_pdf(
    content: bytes,
    *,
    max_pages: int = DEFAULT_MAX_PDF_PAGES,
) -> tuple[str, int]:
    """
    Extract text across all pages of a PDF using PyMuPDF.

    Returns (extracted_text, page_count). Never executes embedded PDF actions.
    """
    validate_pdf_bytes(content)

    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise InvalidPDFError("Unable to parse corrupted or malformed PDF.") from exc

    with doc:
        if doc.is_encrypted:
            raise InvalidPDFError("Encrypted or password-protected PDFs are not supported.")

        page_count = doc.page_count
        if page_count <= 0:
            raise InvalidPDFError("PDF document contains no pages.")
        if page_count > max_pages:
            raise InvalidPDFError(
                f"PDF exceeds maximum allowed page count of {max_pages} pages."
            )

        page_texts: list[str] = []
        has_images = False

        for page in doc:
            text = page.get_text("text")
            if text and text.strip():
                page_texts.append(text.strip())
            elif not has_images and page.get_images(full=True):
                has_images = True

        combined_text = "\n\n".join(page_texts).strip()
        if not combined_text:
            if has_images:
                raise ScannedPDFUnsupportedError(
                    "Scanned or image-only PDF detected. OCR is not supported in this milestone."
                )
            raise ScannedPDFUnsupportedError(
                "No extractable text found in PDF. OCR is not supported in this milestone."
            )

        return combined_text, page_count
