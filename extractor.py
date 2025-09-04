import logging
import json
from pathlib import Path
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from ollama_client import translate

_log = logging.getLogger(__name__)

def extract_and_translate(input_doc_path: Path, output_dir: Path):
    """
    Extracts text from a PDF, translates it, and saves the result to a JSON file.
    Normalizes bounding box coordinates before saving.
    """
    logging.basicConfig(level=logging.INFO)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    pipeline_options = PdfPipelineOptions()
    pipeline_options.images_scale = 3.0
    pipeline_options.generate_page_images = True
    pipeline_options.generate_picture_images = True
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)}
    )
    
    _log.info(f"Converting document: {input_doc_path}")
    conv_res = converter.convert(input_doc_path)
    conv_doc = conv_res.document
    
    texts_data = conv_doc.export_to_dict().get("texts", [])
    translated_blocks = []

    _log.info("Starting text translation...")
    for i, t in enumerate(texts_data):
        field = "content" if "content" in t else "text"
        val = t.get(field) or ""
        
        if val.strip():
            translated_text = translate(val)
            
            bbox = t.get("bbox") or {}
            if not bbox and t.get("prov"):
                bbox = (t["prov"][0].get("bbox") or {})

            l = bbox.get("l", bbox.get("x0", 0))
            t_top = bbox.get("t", bbox.get("y0", 0))
            r = bbox.get("r", bbox.get("x1", 0))
            btm = bbox.get("b", bbox.get("y1", 0))

            # Normalize the bounding box coordinates
            normalized_bbox = [min(l, r), min(t_top, btm), max(l, r), max(t_top, btm)]

            translated_blocks.append({
                "id": i,
                "text": translated_text,
                "original": val,
                "bbox": normalized_bbox,
            })

    output = {
        "blocks": translated_blocks,
        "status": "translation_complete"
    }

    doc_filename = input_doc_path.name
    output_json_path = output_dir / f"{doc_filename}.json"
    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=4, ensure_ascii=False)
        
    _log.info(f"JSON output saved to: {output_json_path}")
    _log.info(f"Translated {len(translated_blocks)} text blocks.")

if __name__ == "__main__":
    input_pdf_path = Path("/home/projects/test/input/sample_translate_1-19.pdf")
    output_directory = Path("/home/projects/test/output/") 
    extract_and_translate(input_pdf_path, output_directory)