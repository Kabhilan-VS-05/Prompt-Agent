from pathlib import Path


def read_text_file(file_path: str) -> str:
    path = Path(file_path)
    return path.read_text(encoding="utf-8")


def read_pdf_file(file_path: str) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as error:
        raise RuntimeError("PDF support requires pypdf. Install it with: pip install pypdf") from error

    reader = PdfReader(file_path)
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages).strip()


def extract_text_from_file(file_path: str) -> str:
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return read_pdf_file(file_path)

    return read_text_file(file_path)
