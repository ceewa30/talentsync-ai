import pymupdf


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """
    Extract text from an uploaded PDF using PyMuPDF.
    """

    document = pymupdf.open(
        stream=pdf_bytes,
        filetype="pdf",
    )

    try:
        extracted_text = []

        for page in document:
            page_text = page.get_text()
            extracted_text.append(page_text)

        return "\n".join(extracted_text).strip()

    finally:
        document.close()
