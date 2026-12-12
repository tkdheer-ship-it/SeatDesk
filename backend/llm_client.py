import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from pydantic import ValidationError

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from schemas import TripQuery

load_dotenv()

class LLMParseError(Exception):
    pass

def extract_trip_query(text: str) -> TripQuery:
    mode = os.getenv("LLM_MODE", "mock").strip().lower()
    if mode == "mock":
        try:
            from mock_llm import mock_parse_trip_request
        except ImportError as exc:
            raise LLMParseError("The supplied mock_llm.py is missing from the repository root") from exc
        raw_reply = mock_parse_trip_request(text)
    elif mode == "gemini":
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise LLMParseError("GEMINI_API_KEY is not configured")
        try:
            from google import genai
            from google.genai import types
            client = genai.Client(api_key=api_key)
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=text,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=TripQuery,
                    system_instruction=(
                        "Extract intercity bus trip search filters into JSON with keys: "
                        "origin, destination, max_fare_inr, bus_type (use null if absent). "
                        "Allowed cities: Bengaluru, Chennai, Hyderabad, Pune, Mumbai, Goa. "
                        "Allowed bus types: AC Sleeper, AC Seater, Non-AC Seater."
                    ),
                ),
            )
            raw_reply = response.text or ""
        except Exception as exc:
            raise LLMParseError(f"Gemini request failed: {exc}") from exc
    else:
        raise LLMParseError(f"Unsupported LLM_MODE: {mode}")
    if not raw_reply or not raw_reply.strip():
        raise LLMParseError("Empty reply from language model")
    try:
        return TripQuery.model_validate_json(raw_reply)
    except ValidationError as exc:
        raise LLMParseError(f"Invalid JSON structure from language model: {exc}") from exc
