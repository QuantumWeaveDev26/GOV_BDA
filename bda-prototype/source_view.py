"""Render one local PDF page and its word coordinates for reviewer inspection."""
import re
from extraction import OCR_MAX_EDGE, MAX_PAGES, PDFIUM_LOCK, OrderError, pdfium, render_page_images


def page_preview(data, number):
    try:
        with PDFIUM_LOCK, pdfium.PdfDocument(data) as document:
            if not 1 <= number <= len(document) <= MAX_PAGES:
                raise OrderError("Choose a valid source page.")
            page = document[number - 1]
            width, height = page.get_size()
            if min(width, height) <= 0:
                raise OrderError("Invalid page dimensions.")
            words = []
            text = page.get_textpage()
            try:
                count = text.count_chars()
                if count and count <= 30000 and not page.get_rotation():
                    content = text.get_text_range(0, count)
                    left, _, _, top = page.get_bbox()
                    # PDFium indexes can differ for generated or surrogate characters.
                    # Do not claim a match if those indexes cannot be aligned.
                    if len(content) == count:
                        for token in re.finditer(r"\S+", content):
                            rects = []
                            for i in range(text.count_rects(token.start(), len(token.group()))):
                                x, y, x2, y2 = text.get_rect(i)
                                rects.append([(x-left)/width, (top-y2)/height,
                                              (x2-x)/width, (y2-y)/height])
                            words.append([token.group(), rects])
            finally:
                text.close()
                page.close()
            image = render_page_images(document, [number], 1650, "JPEG")[number]
            scale = min(3.5, OCR_MAX_EDGE / max(width, height))
            return {"image": image, "words": words, "ocr_size": [width*scale, height*scale]}
    except pdfium.PdfiumError as exc:
        raise OrderError("Unable to render this PDF page.") from exc
