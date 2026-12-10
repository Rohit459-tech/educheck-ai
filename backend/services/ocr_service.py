from pathlib import Path

from pypdf import PdfReader


def extract_text(path: Path):
    """Return (text, note). Image OCR uses Tesseract when it is installed."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            reader = PdfReader(str(path))
            pages = []
            for page in reader.pages:
                pages.append(page.extract_text() or "")
            text = "\n".join(pages).strip()
            if text:
                return text, "Text extracted from the PDF."
            return "", "This PDF has no selectable text. Type the answer in the text box, or install Tesseract and upload a clearer scan."
        except Exception as exc:
            return "", f"The PDF could not be read ({exc})."

    if suffix in {".png", ".jpg", ".jpeg"}:
        try:
            import pytesseract
            from PIL import Image

            text = pytesseract.image_to_string(Image.open(path)) or ""
            text = text.strip()
            if text:
                return text, "Text extracted from the image with Tesseract OCR."
            return "", "Tesseract ran, but no text was found in the image. You can type the answer below."
        except Exception:
            return "", (
                "Image OCR needs Tesseract installed on this computer. "
                "The file was saved. Type the answer in the text box, or paste the text on the teacher review page."
            )

    return "", "This file type does not support text extraction."
