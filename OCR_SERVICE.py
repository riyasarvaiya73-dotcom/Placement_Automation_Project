import pytesseract
from PIL import Image
import pymupdf
import os


# Connect Python with Tesseract OCR
if os.name == "nt":
    pytesseract.pytesseract.tesseract_cmd = os.getenv(
        "TESSERACT_CMD",
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )
else:
    pytesseract.pytesseract.tesseract_cmd = os.getenv(
        "TESSERACT_CMD",
        "/usr/bin/tesseract"
    )



def extract_text_from_image(image_path):

    image = Image.open(image_path)

    extracted_text = pytesseract.image_to_string(
        image,
        lang="eng"
    )

    return extracted_text

def extract_text_from_pdf(pdf_path):

    pdf_document = pymupdf.open(pdf_path)

    extracted_text = ""

    for page_number, page in enumerate(pdf_document):

        page_text = page.get_text()

        # If PDF has no selectable text, use OCR
        if not page_text.strip():

            print(f"Applying OCR on page {page_number + 1}")

            pix = page.get_pixmap(
                matrix=pymupdf.Matrix(2, 2)
            )

            image = Image.frombytes(
                "RGB",
                [pix.width, pix.height],
                pix.samples
            )

            page_text = pytesseract.image_to_string(
                image,
                lang="eng"
            )

        extracted_text += page_text + "\n"

    pdf_document.close()

    return extracted_text