import logging
import ollama

_log = logging.getLogger(__name__)
OLLAMA_HOST_URL = "http://10.12.196.204:11434"
ollama_client = ollama.Client(host=OLLAMA_HOST_URL)

def translate(text: str, src: str = "jp", dest: str = "en") -> str:
    """Translates text from source to destination language using Ollama."""
    _log.info(f"Translating text using Ollama from {src} to {dest}")
    if not text or not text.strip():
        return text
    try:
        prompt = (
            "Translate the following text into English in a professional, business-formal tone. "
            "If the text cannot be translated or does not require translation (such as symbols, numbers, or bullet points), "
            "Return the original text without any explanation. "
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

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_text = "これはテストテキストです。"
    translated_text = translate(test_text)
    _log.info(f"Original: {test_text}")
    _log.info(f"Translated: {translated_text}")