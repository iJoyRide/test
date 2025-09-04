import logging
import json
from pathlib import Path
import ollama
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
_log = logging.getLogger(__name__)
OLLAMA_HOST_URL = "http://10.12.196.204:11434"
ollama_client = ollama.Client(host=OLLAMA_HOST_URL)
IMAGE_RESOLUTION_SCALE = 3.0
def translate(text: str, src: str = "jp", dest: str = "en") -> str:
    _log.info(f"Translating text using Ollama from {src} to {dest}")
    if not text or not text.strip():
        return text
    try:
        prompt = (
            "Translate the following text into English in a professional, business-formal tone. "
            "If the text cannot be translated or does not require translation (such as symbols, numbers, or bullet points), "
            "Return the original text without any explanation. "
            "Keep to the same length as the original text as much as possible"
            "Respond ONLY with the translation. Do not include explanations, multiple options, or any commentary.\n\n"
            f"Text:\n{text}"
        )
        resp = ollama_client.chat(
            model="gemma3:4b",
            messages=[{"role": "user", "content": prompt}],
        )
        return resp["message"]["content"].strip()
    except Exception as e:
        _log.error(f"Ollama translation error: {e}")
        return text  # fall back to original
def restructure_json(input_json_path, output_json_path):
    try:
        with open(input_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Error: The file {input_json_path} was not found."); return
    except json.JSONDecodeError:
        print(f"Error: Could not decode JSON from the file {input_json_path}."); return
    new_blocks = []
    for i, t in enumerate(data.get("texts", [])):
        # Docling exports bbox either directly (x0/y0/x1/y1) or under prov[0].bbox.{l,t,r,b}
        bbox = t.get("bbox") or {}
        if not bbox and t.get("prov"):
            bbox = (t["prov"][0].get("bbox") or {})
        # normalize keys
        l = bbox.get("l", bbox.get("x0", 0))
        t_top = bbox.get("t", bbox.get("y0", 0))
        r = bbox.get("r", bbox.get("x1", 0))
        btm = bbox.get("b", bbox.get("y1", 0))
        new_blocks.append({
            "id": i,
            "type": "text",
            "bbox": [l, t_top, r, btm],
            "original": t.get("orig", t.get("content") or t.get("text", "")),
            "color": [0, 0, 0],
            "translated_text": t.get("text", "")
        })
    output = {
        "rebuild_text_status": "pending",
        "blocks": new_blocks,
        "translate_text_status": "done",
        "redact_text_status": "pending",
        "extract_text_status": "done"
    }
    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=4, ensure_ascii=False)
    print(f"JSON successfully restructured and saved to {output_json_path}")
def main():
    logging.basicConfig(level=logging.INFO)
    input_doc_path = Path("/home/projects/test/input/sample_translate_1-25.pdf")
    output_dir = Path("scratch")
    output_dir.mkdir(parents=True, exist_ok=True)
    # Docling pipeline
    pipeline_options = PdfPipelineOptions()
    pipeline_options.images_scale = IMAGE_RESOLUTION_SCALE
    pipeline_options.generate_page_images = True
    pipeline_options.generate_picture_images = True
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)}
    )
    _log.info(f"Converting document: {input_doc_path}")
    conv_res = converter.convert(input_doc_path)
    conv_doc = conv_res.document
    doc_filename = conv_res.input.file.name
    # 1) Export ORIGINAL dict (this contains the flat `texts` list we will mutate)
    orig_json_path = output_dir / f"{doc_filename}-orig.json"
    orig_dict = conv_doc.export_to_dict()
    with open(orig_json_path, "w", encoding="utf-8") as f:
        json.dump(orig_dict, f, ensure_ascii=False, indent=2)
    _log.info(f"Saved original JSON to: {orig_json_path}")
    # 2) Translate by iterating the FLATTENED TEXTS LIST
    data = orig_dict  # work in-memory
    texts = data.get("texts", [])
    translated_count = 0
    for t in texts:
        # prefer 'content' then 'text' (Docling uses either depending on version/item)
        field = "content" if "content" in t else "text"
        val = t.get(field) or ""
        if not val.strip():
            continue
        # preserve original text
        if "orig" not in t:
            t["orig"] = val
        t[field] = translate(val)
        translated_count += 1
    translated_json_path = output_dir / f"{doc_filename}-translated.json"
    with open(translated_json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    _log.info(f"Saved translated JSON to: {translated_json_path}")
    _log.info(f"Translation complete. Translated {translated_count} text blocks.")
    # 3) Optional: your restructuring step
    restructure_json(translated_json_path, output_dir / "reformatted_translated.json")
if __name__ == "__main__":
    main()
