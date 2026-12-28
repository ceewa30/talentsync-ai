from pathlib import Path

from fastapi import HTTPException, UploadFile

MAX_FILE_SIZE = 5 * 1024 * 1024


async def validate_pdf_upload(file: UploadFile) -> bytes:
    filename = Path(file.filename or "").name

    if not filename or Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed.",
        )

    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=415,
            detail="Invalid PDF content type.",
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty.",
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size must not exceed 5 MB.",
        )

    if not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file.",
        )

    return content
