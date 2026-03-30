from typing import Dict

from utils.file_reader import extract_text_from_file
from utils.ollama_client import generate_json_with_ollama, generate_text_with_ollama


def summarize_text(text: str, ollama_config: Dict[str, str]) -> str:
    prompt = f"""
Summarize the following text clearly and concisely.
Focus on the most important points.

Text:
\"\"\"{text}\"\"\"
""".strip()
    return generate_text_with_ollama(prompt, ollama_config)


def extract_key_points(text: str, ollama_config: Dict[str, str]) -> Dict[str, object]:
    prompt = f"""
Extract the key points from the text and return valid JSON only.

Schema:
{{
  "summary": "",
  "key_points": ["point 1", "point 2"],
  "sentiment": "positive|neutral|negative|mixed"
}}

Text:
\"\"\"{text}\"\"\"
""".strip()
    return generate_json_with_ollama(prompt, ollama_config)


def compare_documents(text_a: str, text_b: str, ollama_config: Dict[str, str]) -> Dict[str, object]:
    prompt = f"""
Compare the following two documents and return valid JSON only.

Schema:
{{
  "similarities": ["item 1"],
  "differences": ["item 1"],
  "recommendation": ""
}}

Document A:
\"\"\"{text_a}\"\"\"

Document B:
\"\"\"{text_b}\"\"\"
""".strip()
    return generate_json_with_ollama(prompt, ollama_config)


def analyze_resume(file_path: str, ollama_config: Dict[str, str]) -> Dict[str, object]:
    text = extract_text_from_file(file_path)
    prompt = f"""
Analyze this resume and return valid JSON only.

Schema:
{{
  "candidate_summary": "",
  "skills": ["skill 1"],
  "experience_level": "",
  "strengths": ["strength 1"],
  "concerns": ["concern 1"]
}}

Resume:
\"\"\"{text}\"\"\"
""".strip()
    return generate_json_with_ollama(prompt, ollama_config)
