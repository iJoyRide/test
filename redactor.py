import json
import fitz  # PyMuPDF
from pathlib import Path
import logging

# --- Basic Logging Setup ---
_log = logging.getLogger(__name__)


def redact_and_insert_pdf(input_pdf_path: Path, json_data: dict, output_pdf_path: Path):
    """
    Redacts original text using fill=None (white area) and overlays translated text.
    """
    try:
        doc = fitz.open(input_pdf_path)
    except Exception as e:
        _log.error(f"Error opening PDF: {e}")
        return

    if len(doc) == 0:
        _log.error("The provided PDF file is empty.")
        return

    page = doc[0]
    page_height = page.rect.height
    image_scale = 3.0
    redacted_count = 0

    # --- Phase 1: Add redaction annotations (no fill) ---
    for block in json_data.get("blocks", []):
        bbox = block.get("bbox")
        if not bbox or len(bbox) != 4:
            _log.warning(f"Skipping block with invalid bbox: {bbox}")
            continue

        # Scale and flip coordinates
        x0 = bbox[0]
        y0 = bbox[1]
        x1 = bbox[2]
        y1 = bbox[3]
        y0_pdf = page_height - y1
        y1_pdf = page_height - y0

        rect = fitz.Rect(x0, y0_pdf, x1, y1_pdf)
        page.add_redact_annot(rect, fill=None)
        redacted_count += 1

    print(f"✅ Added {redacted_count} redactions.")
    if redacted_count > 0:
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_REMOVE)

    # --- Phase 2: Insert translated text ---
    for block in json_data.get("blocks", []):
        translated = block.get("text", "").strip()
        bbox = block.get("bbox")

        if not translated or not bbox or len(bbox) != 4:
            continue

        # Scale and flip again
        y0 = bbox[1]
        x0 = bbox[0]
        x1 = bbox[2]
        y1 = bbox[3]
        y0_pdf = page_height - y1
        y1_pdf = page_height - y0

        rect = fitz.Rect(x0, y0_pdf, x1, y1_pdf)

        # --- Font settings ---
        fontname = "helv"
        fontsize = 10.0
        line_width = rect.width

        # Scale font size to fit
        text_width = fitz.get_text_length(translated, fontname, fontsize)
        scale = min(1.0, line_width / text_width) if text_width > 0 else 1.0
        scaled_font_size = max(8, fontsize * scale)

        text_x = rect.x0 + 3
        text_y =rect.y0 + 11
        
        # Draw text in black
        page.insert_text(
            (text_x , text_y),
            translated,
            fontname=fontname,
            fontsize=scaled_font_size,
            color=(0, 0, 0),
        )

    # --- Save ---
    doc.save(output_pdf_path, garbage=4, deflate=True, clean=True)
    doc.close()
    print(f"✅ Done. Output saved to: {output_pdf_path}")


if __name__ == "__main__":
    # Configure logging to show info messages
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    # --- File paths ---
    project_root = Path("/var/home/projects/test/")
    input_pdf_name = "sample_translate_1-19.pdf"

    input_pdf = project_root / "input" / input_pdf_name
    json_path = project_root / f"output/{input_pdf_name}.json"
    output_pdf = project_root / f"translated/{input_pdf.stem}_translated.pdf"

    # --- Load the JSON ---
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        _log.error(f"JSON file not found: {json_path}")
        exit()
    except json.JSONDecodeError:
        _log.error(f"Error decoding JSON from: {json_path}")
        exit()

    # --- Run ---
    redact_and_insert_pdf(input_pdf, data, output_pdf)
