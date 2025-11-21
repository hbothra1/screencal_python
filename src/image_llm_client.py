"""
Image LLM Client interface for extracting events from images.
Supports StubImageLLMClient (offline), OpenAIImageLLMClient (OpenAI), Llama32ImageLLMClient (HF Inference API), Qwen25ImageLLMClient (Qwen via Hugging Face), and Phi4mmImageLLMClient (Phi-4 Multimodal via Hugging Face).
experiment-openai-image-llm-client version uses a four-step extraction pipeline with detailed logging.
"""

import base64
import io
import json
import os
import re
import sys
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any, Tuple
from PIL import Image
import requests
from dateutil import tz as dateutil_tz
import datetime
from pathlib import Path  # <-- Re-added this import

# Assuming VisionEvent is in this file or imported
from src.event_models import VisionEvent
from src.logging_helper import Log

# (Keep MAX_IMAGE_SIZE and MAX_IMAGE_DIMENSION)
MAX_IMAGE_SIZE = 20 * 1024 * 1024
MAX_IMAGE_DIMENSION = 10000


def _get_bundled_api_key() -> Optional[str]:
    """
    Get API key from app bundle Resources directory (when running as .app).
    Returns None if not running as bundle or key file not found.
    """
    try:
        # Check if running as a bundled app (py2app)
        # py2app sets sys.frozen = True and sys.executable points to the binary inside .app/Contents/MacOS/
        if hasattr(sys, 'frozen') and getattr(sys, 'frozen', False):
            # Running as bundle - find Resources directory
            executable_path = Path(sys.executable)
            resources_dir = None
            
            # If executable is inside .app/Contents/MacOS/ScreenCal, go up to Resources
            if 'Contents' in str(executable_path):
                # Path is like: /path/to/ScreenCal.app/Contents/MacOS/ScreenCal
                # Resources is at: /path/to/ScreenCal.app/Contents/Resources
                resources_dir = executable_path.parent.parent / 'Resources'
            else:
                # Try to find .app bundle by looking for Contents directory
                # Walk up from executable to find .app bundle
                current = executable_path.parent
                while current != current.parent:  # Stop at root
                    if current.suffix == '.app' or (current / 'Contents').exists():
                        resources_dir = current / 'Contents' / 'Resources'
                        break
                    current = current.parent
            
            if resources_dir is None:
                return None
            
            api_key_file = resources_dir / 'apiKey'
            if api_key_file.exists():
                api_key = api_key_file.read_text(encoding='utf-8').strip()
                if api_key:
                    Log.info("API key loaded from app bundle Resources")
                    return api_key
    except Exception as e:
        Log.warn(f"Error reading bundled API key: {e}")
    
    return None


def _get_bundled_hf_token() -> Optional[str]:
    """
    Get Hugging Face token from app bundle Resources directory (when running as .app).
    Returns None if not running as bundle or token file not found.
    """
    try:
        # Check if running as a bundled app (py2app)
        if hasattr(sys, 'frozen') and getattr(sys, 'frozen', False):
            # Running as bundle - find Resources directory
            executable_path = Path(sys.executable)
            resources_dir = None
            
            # If executable is inside .app/Contents/MacOS/ScreenCal, go up to Resources
            if 'Contents' in str(executable_path):
                resources_dir = executable_path.parent.parent / 'Resources'
            else:
                # Try to find .app bundle by looking for Contents directory
                current = executable_path.parent
                while current != current.parent:  # Stop at root
                    if current.suffix == '.app' or (current / 'Contents').exists():
                        resources_dir = current / 'Contents' / 'Resources'
                        break
                    current = current.parent
            
            if resources_dir is None:
                return None
            
            hf_token_file = resources_dir / 'HF_TOKEN'
            if hf_token_file.exists():
                hf_token = hf_token_file.read_text(encoding='utf-8').strip()
                if hf_token:
                    Log.info("Hugging Face token loaded from app bundle Resources")
                    return hf_token
    except Exception as e:
        Log.warn(f"Error reading bundled HF token: {e}")
    
    return None


class ImageLLMClient(ABC):
    # (No changes to the ABC)
    @abstractmethod
    def extract_event(self, image: Image.Image, context: dict) -> Optional[VisionEvent]:
        pass

# (Stub clients remain the same)
class StubImageLLMClient(ImageLLMClient):
    """
    Stub LLM client for offline testing.
    Returns a hardcoded event for testing purposes.
    """
    
    def extract_event(self, image: Image.Image, context: dict) -> Optional[VisionEvent]:
        """Stub implementation - returns hardcoded event in real API response format."""
        Log.section("Stub LLM Client")
        Log.info("Using stub LLM client (offline mode)")
        
        # Simulate API response time
        import time
        import random
        delay = random.uniform(2.0, 4.0)
        Log.info(f"Simulating API response time: {delay:.1f} seconds")
        time.sleep(delay)
        Log.info("Simulated API response received")

        # Simulate the *final* JSON output of the 3-step process
        stub_response_content = json.dumps({
            "title": "Sample Meeting",
            "date": "2024-11-15",
            "time": "10:30",
            "description": "Quarterly business review.",
            "participants": ["Alice", "Bob", "Charlie"],
            "location": "Conference Room A",
            "planning_context": "Alice proposed 10:30, Bob and Charlie agreed.",
            "raw_snippets": ["Alice: How about 10:30?", "Bob: Works for me"]
        })
        try:
            event_data = json.loads(stub_response_content)
            if event_data is None:
                Log.info("No calendar event detected in stub client")
                return None

            vision_event = VisionEvent(
                title=event_data.get('title'),
                date=event_data.get('date'),
                time=event_data.get('time'),
                description=event_data.get('description'),
                participants=event_data.get('participants', []),
                location=event_data.get('location'),
                planning_context=event_data.get('planning_context'),
                raw_snippets=event_data.get('raw_snippets', [])
            )

            if not vision_event.is_valid():
                Log.warn("Extracted stub event is invalid (missing required fields)")
                return None

            Log.info(f"Event extracted (stub): title={vision_event.title}, date={vision_event.date}")
            return vision_event
        except Exception as e:
            Log.error(f"Unexpected error in StubImageLLMClient: {e}")
            return None

class StubImageLLMClient_NoEventDetected(ImageLLMClient):
    """
    Stub LLM client that simulates no event detected in the image.
    """
    def extract_event(self, image, context):
        Log.section("Stub LLM Client - No Event Detected")
        Log.info("Using stub LLM client (offline mode - no event)")
        import time
        import random
        delay = random.uniform(2.0, 4.0)
        Log.info(f"Simulating API response time: {delay:.1f} seconds")
        time.sleep(delay)
        Log.info("Simulated API response received")
        Log.info("Simulating: LLM detected NO calendar event in the image.")
        return None

# --- OPENAI CLIENT (4-STEP PIPELINE) ---

class OpenAIImageLLMClient(ImageLLMClient):
    """
    OpenAI Vision API client for real event extraction.
    Executes a 4-step pipeline designed to avoid safety-filter refusals:
    1.  (Vision)  Image -> Raw OCR text
    2.  (Text)    Raw text -> Structured Speaker: Message log
    3.  (Text)    Structured log -> Planning Context (JSON)
    4.  (Text)    Planning Context + System time -> Final Event (JSON)
    """
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.api_url = "https://api.openai.com/v1/chat/completions"
        self.model = "gpt-4o-mini"
    
    def _validate_image(self, image: Image.Image) -> bool:
        # (Unchanged)
        try:
            if image is None: Log.error("Image is None"); return False
            width, height = image.size
            if width == 0 or height == 0: Log.error(f"Invalid image dimensions: {width}x{height}"); return False
            if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION: Log.warn(f"Image too large: {width}x{height}")
            try: _ = image.mode; _ = image.format
            except Exception: Log.error("Image appears corrupted"); return False
            return True
        except Exception as e:
            Log.error(f"Image validation failed: {e}"); return False
    
    def _image_to_base64(self, image: Image.Image) -> Optional[str]:
        # (Unchanged)
        try:
            if image.mode != 'RGB': image = image.convert('RGB')
            buffer = io.BytesIO()
            image.save(buffer, format='JPEG', quality=85, optimize=True)
            buffer.seek(0)
            image_bytes = buffer.getvalue()
            if len(image_bytes) > MAX_IMAGE_SIZE:
                Log.warn(f"Image size {len(image_bytes)} bytes exceeds limit, compressing...")
                buffer = io.BytesIO()
                image.save(buffer, format='JPEG', quality=60, optimize=True)
                image_bytes = buffer.getvalue()
                if len(image_bytes) > MAX_IMAGE_SIZE:
                    Log.error(f"Image too large after compression: {len(image_bytes)} bytes"); return None
            base64_string = base64.b64encode(image_bytes).decode('utf-8')
            Log.info(f"Image converted to base64: {len(base64_string)} chars")
            return base64_string
        except Exception as e:
            Log.error(f"Failed to convert image to base64: {e}"); return None

    def _call_openai_api(self, payload: dict, step_name: str) -> Tuple[Optional[str], Dict[str, Any]]:
        """Helper function to make a call to the OpenAI API."""
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        Log.info(f"Calling OpenAI API (Step: {step_name})...")
        Log.kv({"stage": "llm", "step": step_name, "provider": "openai", "model": self.model, "status": "requesting"})
        
        try:
            response = requests.post(self.api_url, headers=headers, json=payload, timeout=30)
            Log.info(f"API response status (Step {step_name}): {response.status_code}")

            if response.status_code != 200:
                try: error_data = response.json(); Log.error(f"OpenAI API error ({step_name}): {error_data}")
                except: Log.error(f"OpenAI API error ({step_name}, non-JSON): {response.text[:500]}")

            response.raise_for_status()
            result = response.json()
            usage = result.get('usage') or {}
            content = result.get('choices', [{}])[0].get('message', {}).get('content', '')

            if not content:
                Log.warn(f"Empty response content from OpenAI ({step_name})")
                Log.kv({"stage": "llm", "step": step_name, "result": "failed", "reason": "empty_response"})
                return None, usage

            # Log the actual content to help debug refusals
            if len(content) < 100:
                Log.info(f"API response ({step_name}): {content}")
            else:
                Log.info(f"API call successful (Step: {step_name}). Content length: {len(content)}")
            
            Log.kv({"stage": "llm", "step": step_name, "result": "success", "content_length": len(content)})
            return content.strip(), usage

        except requests.exceptions.RequestException as e:
            Log.error(f"OpenAI API request failed ({step_name}): {e}")
            Log.kv({"stage": "llm", "step": step_name, "result": "failed", "reason": "api_error", "error": str(e)})
            return None, {}
        except Exception as e:
            Log.error(f"Unexpected error during API call ({step_name}): {e}")
            Log.kv({"stage": "llm", "step": step_name, "result": "failed", "reason": "api_unexpected_error", "error": str(e)})
            return None, {}

    def _parse_json_from_content(self, content: str, step_name: str) -> Optional[Dict[str, Any]]:
        """Parses a JSON object from the LLM's text response."""
        Log.info(f"Parsing JSON for Step: {step_name}...")
        try:
            content_cleaned = content
            if content.startswith('```json'):
                content_cleaned = '\n'.join(content.split('\n')[1:-1])
            elif content.startswith('```'):
                 content_cleaned = '\n'.join(content.split('\n')[1:-1])

            if content_cleaned.lower() == 'null':
                Log.info(f"LLM explicitly returned null ({step_name})")
            return None
                
            data = json.loads(content_cleaned)

            if data is None:
                Log.info(f"LLM returned JSON 'null' ({step_name})")
            return None
                
            return data

        except json.JSONDecodeError:
            Log.warn(f"Could not parse JSON from response ({step_name}): {content[:200]}...")
            Log.kv({"stage": "llm", "step": step_name, "result": "failed", "reason": "json_parse_error"})
            return None
        except Exception as e:
            Log.error(f"Unexpected error parsing JSON ({step_name}): {e}")
            return None
    
    def extract_event(self, image: Image.Image, context: dict) -> Optional[VisionEvent]:
        """
        Extract event using a 4-step OpenAI Vision process.
        """
        Log.section("OpenAI LLM Client (4-Step)")
        
        # --- RE-ADDED DEBUG LOGGING ---
        primary_log_path = Log.get_log_path()
        Log.info(f"Primary log file: {primary_log_path}")

        try:
            model_output_log_path = Path(primary_log_path).parent / f"screencal_modeloutput_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
            Log.info(f"Model output log file: {model_output_log_path}")
        except Exception as path_e:
            Log.error(f"Failed to create model output log path: {path_e}")
            # Fallback or disable if we can't create the path
            model_output_log_path = None

        def write_model_output(section_title: str, content: str):
            if not model_output_log_path:
                return # Logging is disabled
            try:
                with open(model_output_log_path, 'a', encoding='utf-8') as model_log_file:
                    model_log_file.write(f"===== {section_title} =====\n")
                    if content:
                        model_log_file.write(content)
                        if not content.endswith("\n"):
                            model_log_file.write("\n")
                    else:
                        model_log_file.write("(empty)\n")
                    model_log_file.write("\n")
            except Exception as log_error:
                Log.warn(f"Failed to write model output log ({section_title}): {log_error}")
        # --- END OF DEBUG LOGGING SETUP ---
        
        def format_usage_for_log(usage: Dict[str, Any]) -> str:
            if not usage:
                return "prompt_tokens: unknown\ncompletion_tokens: unknown\ntotal_tokens: unknown"
            prompt_tokens = usage.get("prompt_tokens", "unknown")
            completion_tokens = usage.get("completion_tokens", "unknown")
            total_tokens = usage.get("total_tokens", "unknown")
            return (
                f"prompt_tokens: {prompt_tokens}\n"
                f"completion_tokens: {completion_tokens}\n"
                f"total_tokens: {total_tokens}"
            )
        
        
        # --- PRE-FLIGHT CHECKS ---
        if not self._validate_image(image):
            Log.error("Image validation failed"); return None
        base64_image = self._image_to_base64(image)
        if base64_image is None:
            Log.error("Base64 conversion failed"); return None
        
        # --- STEP 1: VISION -> RAW OCR TEXT ---
        prompt_step_1_ocr = (
            "Transcribe every piece of legible text visible in this screenshot exactly as it appears.\n"
            "Output a plain text transcript in chronological reading order, one message per line where possible.\n"
            "Do not add speaker labels, commentary, or extra formatting—just the raw text as printed on screen."
        )
        
        payload_step_1 = {
            "model": self.model,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": prompt_step_1_ocr},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
            ]}],
            "max_tokens": 1500,
            "temperature": 0.1
        }
        
        raw_text_dump, step1_usage = self._call_openai_api(payload_step_1, "1_RawOCR")
        
        # Check for refusal messages (safety filter)
        if raw_text_dump and ("can't assist" in raw_text_dump.lower() or "cannot assist" in raw_text_dump.lower() or "i'm sorry" in raw_text_dump.lower()):
            Log.warn(f"OpenAI safety filter triggered (Step 1). Response: {raw_text_dump}")
            write_model_output("STEP 1 - RAW OCR", f"[REFUSAL] {raw_text_dump}")
            write_model_output("STEP 1 - TOKEN USAGE", format_usage_for_log(step1_usage))
            return None
        
        write_model_output("STEP 1 - RAW OCR", raw_text_dump or "(empty)")
        write_model_output("STEP 1 - TOKEN USAGE", format_usage_for_log(step1_usage))
        if not raw_text_dump:
            return None

        # --- STEP 2: RAW TEXT -> STRUCTURED LOG ---
        prompt_step_2_structure = (
            "You will receive plain text copied directly from a chat transcript. "
            "Rewrite it into a structured conversation log where each line follows the format:\n"
            "`Speaker Name: Message text`\n\n"
            "Rules:\n"
            "- Preserve the chronological order.\n"
            "- Use the speaker names exactly as presented in the text. If a speaker name is not explicit, infer a reasonable label (e.g. 'Me', 'Unknown') based on the wording, but never invent new content.\n"
            "- Keep the original message wording; do not paraphrase or censor.\n"
            "- Remove duplicate timestamps or UI boilerplate if present.\n"
            "- Return only the structured conversation log."
        )
        step_2_prompt_text = (
            f"Raw chat text:\n\"\"\"\n{raw_text_dump}\n\"\"\"\n\n{prompt_step_2_structure}"
        )
        payload_step_2_structure = {
                "model": self.model,
            "messages": [{"role": "user", "content": [{"type": "text", "text": step_2_prompt_text}]}],
            "max_tokens": 1500,
                "temperature": 0.1
            }

        structured_conversation_log, step2_structure_usage = self._call_openai_api(payload_step_2_structure, "2_StructureLog")
        write_model_output("STEP 2 - STRUCTURED LOG", structured_conversation_log or "(empty)")
        write_model_output("STEP 2 - TOKEN USAGE", format_usage_for_log(step2_structure_usage))
        if not structured_conversation_log:
            return None
        
        # --- STEP 3: STRUCTURED LOG -> PLANNING CONTEXT (JSON) ---
        prompt_step_3_context = (
            f"Analyze the following conversation log. Your task is to find a *single, clearly confirmed* calendar event.\n\n"
            f"**CRITICAL RULES:**\n"
            f"1.  A confirmed event requires a clear **Proposal** (e.g., 'Let's meet at 5?') and a clear, *recent* **Confirmation** (e.g., 'Ok!', 'Sounds good').\n"
            f"2.  The Confirmation *must* happen chronologically *after* the Proposal and be *close in time*. A message at 9 PM is **NOT** a reply to a message at 1 PM.\n"
            f"3.  If you see declining messages (e.g., 'I can't', 'impossible', 'short notice pe') after a proposal, that proposal is **NOT** confirmed.\n"
            f"4.  If multiple plans are discussed, only extract the *one* that is most clearly confirmed by participants.\n\n"
            f"**Conversation Log:**\n"
            f"\"\"\"\n"
            f"{structured_conversation_log}\n"
            f"\"\"\"\n\n"
            f"**Your Task:**\n"
            f"First, reason step-by-step (in your head): 1. List all proposals. 2. Check each for a *recent* confirmation. 3. Filter out any declined or unconfirmed proposals.\n"
            f"Then, return a JSON object *only for the one confirmed plan* with the following fields:\n"
            f"- all_participants: string[] (An array of all unique speaker names from the *entire* log. Example: [\"Alice\", \"Bob\", \"Me\"])\n"
            f"- relevant_snippets: string[] (An array of the *exact* log lines (e.g., \"Speaker: Message\") for the *confirmed* proposal and its *confirmation*. Do not include unrelated small talk or other proposals.)\n"
            f"- planning_summary: string (A 1-2 sentence summary of the *confirmed* planning process. Example: \"Alice proposed a coffee meeting for tomorrow, 'Me' suggested 10am, and Alice confirmed.\")\n\n"
            "If no event is clearly *proposed and confirmed* in close chronological order, return null."
        )
        
        payload_step_3 = {
            "model": self.model,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt_step_3_context}]}],
            "max_tokens": 1000,
            "temperature": 0.0,
            "response_format": {"type": "json_object"}
        }
        
        planning_context_json_str, step3_usage = self._call_openai_api(payload_step_3, "3_Context")
        write_model_output("STEP 3 - CONTEXT (RAW)", planning_context_json_str or "(empty)")
        write_model_output("STEP 3 - TOKEN USAGE", format_usage_for_log(step3_usage))
        if not planning_context_json_str:
            return None

        planning_context_data = self._parse_json_from_content(planning_context_json_str, "3_Context")
        write_model_output("STEP 3 - CONTEXT (PARSED)", json.dumps(planning_context_data, indent=2) if planning_context_data else "null")
        if not planning_context_data:
            Log.info("No event planning context found in log.")
            Log.kv({"stage": "llm", "step": 3, "result": "no_event"})
            return None

        # --- STEP 4: CONTEXT + SYSTEM TIME -> FINAL EVENT (JSON) ---
        now = datetime.datetime.now()
        local_tz = dateutil_tz.tzlocal()
        system_time_context = (
            f"- System Date: {now.strftime('%Y-%m-%d')}\n"
            f"- System Time: {now.strftime('%H:%M:%S')}\n"
            f"- System Time Zone: {str(local_tz)}\n"
            f"- Day of Week: {now.strftime('%A')}\n"
        )
        
        prompt_step_3_extraction = (
            f"You are an event creation assistant. Your task is to create a calendar event JSON object based on the provided system time and the planning context.\n\n"
            f"**System Time Context (Current Moment):**\n"
            f"{system_time_context}\n"
            f"**Planning Context from Chat:**\n"
            f"\"\"\"\n"
            f"{json.dumps(planning_context_data, indent=2)}\n"
            f"\"\"\"\n\n"
            f"**Instructions:**\n"
            f"1.  Use the `System Time Context` to resolve all relative dates/times (e.g., \"tomorrow\", \"next Tuesday\", \"in an hour\").\n"
            f"2.  The event `title` should be based on the snippets (e.g., \"Coffee Meeting\", \"Project Sync\").\n"
            f"3.  Return the `date` in \"YYYY-MM-DD\" format, resolved to the system time zone.\n"
            f"4.  Return the `time` in \"HH:MM\" (24-hour) format, resolved to the system time zone.\n"
            f"5.  Use the `planning_summary` from the context for the `planning_context` field.\n"
            f"6.  Pass through `all_participants` and `relevant_snippets` directly.\n"
            f"7.  The `description` field is for a *formal* description of the event (e.g., \"Discuss Q3 projections\"), if one is mentioned. If not, leave it null.\n\n"
            f"Return a single JSON object with the following fields (use null if a value is not found):\n"
            f"- title: string\n"
            f"- date: string (YYYY-MM-DD)\n"
            f"- time: string (HH:MM)\n"
            f"- description: string | null\n"
            f"- participants: string[]\n"
            f"- location: string | null\n"
            f"- planning_context: string\n"
            f"- raw_snippets: string[]\n\n"
            "If no clear event with a title and date can be extracted, return null."
        )
        
        payload_step_4 = {
            "model": self.model, # You could use gpt-4o (smarter) here if 4o-mini struggles
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt_step_3_extraction}]}],
            "max_tokens": 1000,
            "temperature": 0.0,
            "response_format": {"type": "json_object"}
        }

        final_event_json_str, step4_usage = self._call_openai_api(payload_step_4, "4_Extraction")
        write_model_output("STEP 4 - EXTRACTION (RAW)", final_event_json_str or "(empty)")
        write_model_output("STEP 4 - TOKEN USAGE", format_usage_for_log(step4_usage))
        if not final_event_json_str:
                return None

        event_data = self._parse_json_from_content(final_event_json_str, "4_Extraction")
        write_model_output("STEP 4 - EXTRACTION (PARSED)", json.dumps(event_data, indent=2) if event_data else "null")
        if not event_data:
            Log.info("Could not extract a final event.")
            Log.kv({"stage": "llm", "step": 4, "result": "no_event"})
            return None

        # --- FINAL VALIDATION & CREATION ---
        try:
            vision_event = VisionEvent(
                title=event_data.get('title'),
                date=event_data.get('date'),
                time=event_data.get('time'),
                description=event_data.get('description'),
                participants=event_data.get('participants', []),
                location=event_data.get('location'),
                planning_context=event_data.get('planning_context'),
                raw_snippets=event_data.get('raw_snippets', [])
            )

            if not vision_event.is_valid():
                Log.warn(f"Extracted event is invalid (missing title or date): {event_data}")
                Log.kv({"stage": "llm", "step": 3, "result": "failed", "reason": "invalid_event", "data": str(event_data)})
            return None

            Log.info(f"Event extracted: title={vision_event.title}, date={vision_event.date}, time={vision_event.time}")
            Log.kv({"stage": "llm", "step": 4, "result": "success", "event_title": vision_event.title, "event_date": vision_event.date})
            return vision_event

        except Exception as e:
            Log.error(f"Unexpected error creating final VisionEvent: {e}")
            Log.kv({"stage": "llm", "step": 3, "result": "failed", "reason": "final_creation_error", "error": str(e)})
            return None

# --- LLAMA-3.2 CLIENT ---

class Llama32ImageLLMClient(ImageLLMClient):
    """
    Llama-3.2-11B-Vision client using Hugging Face Inference API.
    Extracts calendar events from images using a single-step vision-to-text process.
    """
    
    def __init__(self, api_token: Optional[str] = None):
        """Initialize the Llama-3.2 client with HF Inference API."""
        Log.section("Llama-3.2 Client Initialization (HF Inference API)")
        
        self.model_id = "meta-llama/Llama-3.2-11B-Vision"
        # Try router API format: https://router.huggingface.co/hf-inference/{model_id}
        self.api_url = f"https://router.huggingface.co/hf-inference/{self.model_id}"
        
        # Get API token from environment or parameter
        self.api_token = api_token or os.getenv("HF_API_TOKEN") or os.getenv("HUGGINGFACE_API_TOKEN")
        
        if not self.api_token:
            Log.warn("No Hugging Face API token found. Set HF_API_TOKEN or HUGGINGFACE_API_TOKEN environment variable.")
            Log.warn("You may still be able to use the API with rate limits, but authentication is recommended.")
        
        Log.info(f"Initialized Llama-3.2 client with model: {self.model_id}")
        Log.info(f"Using HF Inference API: {self.api_url}")
    
    def _validate_image(self, image: Image.Image) -> bool:
        """Validate the input image."""
        try:
            if image is None:
                Log.error("Image is None")
                return False
            width, height = image.size
            if width == 0 or height == 0:
                Log.error(f"Invalid image dimensions: {width}x{height}")
                return False
            if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
                Log.warn(f"Image too large: {width}x{height}")
            try:
                _ = image.mode
                _ = image.format
            except Exception:
                Log.error("Image appears corrupted")
                return False
            return True
        except Exception as e:
            Log.error(f"Image validation failed: {e}")
            return False
    
    def _image_to_base64(self, image: Image.Image) -> Optional[str]:
        """Convert PIL Image to base64 string for API."""
        try:
            if image.mode != 'RGB':
                image = image.convert('RGB')
            buffer = io.BytesIO()
            image.save(buffer, format='JPEG', quality=85, optimize=True)
            buffer.seek(0)
            image_bytes = buffer.getvalue()
            if len(image_bytes) > MAX_IMAGE_SIZE:
                Log.warn(f"Image size {len(image_bytes)} bytes exceeds limit, compressing...")
                buffer = io.BytesIO()
                image.save(buffer, format='JPEG', quality=60, optimize=True)
                image_bytes = buffer.getvalue()
                if len(image_bytes) > MAX_IMAGE_SIZE:
                    Log.error(f"Image too large after compression: {len(image_bytes)} bytes")
                    return None
            base64_string = base64.b64encode(image_bytes).decode('utf-8')
            Log.info(f"Image converted to base64: {len(base64_string)} chars")
            return base64_string
        except Exception as e:
            Log.error(f"Failed to convert image to base64: {e}")
            return None
    
    def _call_hf_inference_api(self, image_base64: str, prompt: str) -> Optional[str]:
        """Call Hugging Face Inference API with image and prompt."""
        headers = {"Content-Type": "application/json"}
        if self.api_token:
            headers["Authorization"] = f"Bearer {self.api_token}"
        
        # HF Inference API expects inputs with image and text
        # Format depends on the model, but typically we send both image and text
        payload = {
            "inputs": {
                "image": f"data:image/jpeg;base64,{image_base64}",
                "text": prompt
            },
            "parameters": {
                "max_new_tokens": 512,
                "temperature": 0.1
            }
        }
        
        # Some models may expect a different format, try alternative if needed
        # Alternative format for vision-language models
        alternative_payload = {
            "inputs": prompt,
            "parameters": {
                "max_new_tokens": 512,
                "temperature": 0.1
            },
            "image": f"data:image/jpeg;base64,{image_base64}"
        }
        
        Log.info(f"Calling HF Inference API: {self.api_url}")
        Log.kv({"stage": "llm", "provider": "llama32", "model": self.model_id, "status": "requesting"})
        
        try:
            # Try primary format first
            response = requests.post(self.api_url, headers=headers, json=payload, timeout=60)
            
            # If that fails, try alternative format
            if response.status_code != 200:
                Log.warn(f"Primary payload format failed (status {response.status_code}), trying alternative...")
                response = requests.post(self.api_url, headers=headers, json=alternative_payload, timeout=60)
            
            Log.info(f"API response status: {response.status_code}")
            
            if response.status_code != 200:
                try:
                    error_data = response.json()
                    Log.error(f"HF Inference API error: {error_data}")
                except:
                    Log.error(f"HF Inference API error (non-JSON): {response.text[:500]}")
                
                # Check for rate limiting or model loading
                if response.status_code == 503:
                    error_text = response.text
                    if "loading" in error_text.lower():
                        Log.warn("Model is still loading. Please wait and try again.")
                    else:
                        Log.error("Service temporarily unavailable (503)")
                elif response.status_code == 429:
                    Log.error("Rate limit exceeded. Please wait and try again.")
                
                return None
            
            result = response.json()
            
            # Handle different response formats from HF API
            if isinstance(result, dict):
                # Some models return {"generated_text": "..."}
                if "generated_text" in result:
                    return result["generated_text"]
                # Some return list of dicts [{"generated_text": "..."}]
                elif isinstance(result.get("generated_text"), list) and len(result["generated_text"]) > 0:
                    if isinstance(result["generated_text"][0], dict):
                        return result["generated_text"][0].get("generated_text", "")
                    else:
                        return result["generated_text"][0]
                # Some return just the text directly in a field
                elif "text" in result:
                    return result["text"]
                # Try to extract any text field
                else:
                    for key in ["output", "result", "content", "response"]:
                        if key in result:
                            return str(result[key])
            elif isinstance(result, list):
                # Sometimes it's a list directly
                if len(result) > 0:
                    if isinstance(result[0], dict):
                        return result[0].get("generated_text", str(result[0]))
                    else:
                        return str(result[0])
            elif isinstance(result, str):
                return result
            
            Log.warn(f"Unexpected response format: {result}")
            return None
            
        except requests.exceptions.Timeout:
            Log.error("HF Inference API request timed out")
            Log.kv({"stage": "llm", "provider": "llama32", "result": "failed", "reason": "timeout"})
            return None
        except requests.exceptions.RequestException as e:
            Log.error(f"HF Inference API request failed: {e}")
            Log.kv({"stage": "llm", "provider": "llama32", "result": "failed", "reason": "api_error", "error": str(e)})
            return None
        except Exception as e:
            Log.error(f"Unexpected error during API call: {e}")
            Log.kv({"stage": "llm", "provider": "llama32", "result": "failed", "reason": "api_unexpected_error", "error": str(e)})
            return None
    
    def _parse_json_from_content(self, content: str) -> Optional[Dict[str, Any]]:
        """Parse JSON from the model's text response."""
        try:
            content_cleaned = content.strip()
            
            # Remove markdown code blocks if present
            if content_cleaned.startswith('```json'):
                content_cleaned = '\n'.join(content_cleaned.split('\n')[1:-1])
            elif content_cleaned.startswith('```'):
                content_cleaned = '\n'.join(content_cleaned.split('\n')[1:-1])
            
            # Try to find JSON object in the response
            # Look for { ... } pattern
            start_idx = content_cleaned.find('{')
            end_idx = content_cleaned.rfind('}')
            
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                content_cleaned = content_cleaned[start_idx:end_idx + 1]
            
            if content_cleaned.lower() == 'null':
                Log.info("Model explicitly returned null")
                return None
            
            data = json.loads(content_cleaned)
            
            if data is None:
                Log.info("Model returned JSON 'null'")
                return None
            
            return data
            
        except json.JSONDecodeError as e:
            Log.warn(f"Could not parse JSON from response: {content[:200]}...")
            Log.kv({"stage": "llm", "result": "failed", "reason": "json_parse_error"})
            return None
        except Exception as e:
            Log.error(f"Unexpected error parsing JSON: {e}")
            return None
    
    def extract_event(self, image: Image.Image, context: dict) -> Optional[VisionEvent]:
        """
        Extract event from image using Llama-3.2-11B-Vision.
        Uses a single-step process: image + prompt -> structured event JSON.
        """
        Log.section("Llama-3.2 LLM Client")
        
        # Validate image
        if not self._validate_image(image):
            Log.error("Image validation failed")
            return None
        
        # Convert image to RGB if needed
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        try:
            import datetime
            from dateutil import tz as dateutil_tz
            
            # Get current system time context
            now = datetime.datetime.now()
            local_tz = dateutil_tz.tzlocal()
            system_time_context = (
                f"- System Date: {now.strftime('%Y-%m-%d')}\n"
                f"- System Time: {now.strftime('%H:%M:%S')}\n"
                f"- System Time Zone: {str(local_tz)}\n"
                f"- Day of Week: {now.strftime('%A')}\n"
            )
            
            # Create comprehensive prompt for event extraction
            prompt = (
                "Extract calendar event information from this image.\n\n"
                "**System Time Context (Current Moment):**\n"
                f"{system_time_context}\n\n"
                "**Instructions:**\n"
                "1. Look for conversation exchanges or appointment details (date, time, description).\n"
                "2. Use the System Time Context to resolve relative dates/times (e.g., 'tomorrow', 'next Tuesday', 'in an hour').\n"
                "3. Extract the event title from the conversation or appointment details.\n"
                "4. Identify all participants mentioned in the conversation.\n"
                "5. Extract location if mentioned.\n"
                "6. Capture any planning context or conversation snippets that led to the event.\n\n"
                "Return a JSON object with the following fields (use null if a value is not found):\n"
                "- title: string (required)\n"
                "- date: string in YYYY-MM-DD format (required, resolved to system time zone)\n"
                "- time: string in HH:MM format (24-hour, resolved to system time zone)\n"
                "- description: string | null (formal event description)\n"
                "- participants: string[] (array of participant names)\n"
                "- location: string | null\n"
                "- planning_context: string | null (summary of how the event was planned)\n"
                "- raw_snippets: string[] (array of relevant message excerpts from the conversation)\n\n"
                "If no clear calendar event with a title and date can be extracted, return null."
            )
            
            Log.info("Processing image with Llama-3.2-11B-Vision via HF Inference API...")
            Log.kv({"stage": "llm", "provider": "llama32", "model": self.model_id, "status": "processing"})
            
            # Convert image to base64
            base64_image = self._image_to_base64(image)
            if base64_image is None:
                Log.error("Base64 conversion failed")
                return None
            
            # Call HF Inference API
            result_text = self._call_hf_inference_api(base64_image, prompt)
            
            if not result_text:
                Log.error("No response from HF Inference API")
                Log.kv({"stage": "llm", "provider": "llama32", "result": "failed", "reason": "no_response"})
                return None
            
            # Remove the prompt from the beginning if present (some models include it)
            if prompt in result_text:
                result_text = result_text.split(prompt)[-1].strip()
            
            Log.info(f"Model response received (length: {len(result_text)} chars)")
            if len(result_text) < 200:
                Log.info(f"Response content: {result_text}")
            else:
                Log.info(f"Response preview: {result_text[:200]}...")
            
            # Parse JSON from response
            event_data = self._parse_json_from_content(result_text)
            
            if not event_data:
                Log.info("No calendar event detected in image")
                Log.kv({"stage": "llm", "provider": "llama32", "result": "no_event"})
                return None
            
            # Create VisionEvent from parsed data
            vision_event = VisionEvent(
                title=event_data.get('title'),
                date=event_data.get('date'),
                time=event_data.get('time'),
                description=event_data.get('description'),
                participants=event_data.get('participants', []),
                location=event_data.get('location'),
                planning_context=event_data.get('planning_context'),
                raw_snippets=event_data.get('raw_snippets', [])
            )
            
            if not vision_event.is_valid():
                Log.warn(f"Extracted event is invalid (missing required fields): {event_data}")
                Log.kv({"stage": "llm", "provider": "llama32", "result": "failed", "reason": "invalid_event"})
                return None
            
            Log.info(f"Event extracted: title={vision_event.title}, date={vision_event.date}, time={vision_event.time}")
            Log.kv({
                "stage": "llm",
                "provider": "llama32",
                "result": "success",
                "event_title": vision_event.title,
                "event_date": vision_event.date,
                "event_time": vision_event.time
            })
            
            return vision_event
            
        except Exception as e:
            Log.error(f"Error extracting event with Llama-3.2: {e}")
            Log.kv({"stage": "llm", "provider": "llama32", "result": "failed", "error": str(e)})
            return None

# --- QWEN 2.5 CLIENT (HF INFERENCE API) ---

class Qwen25ImageLLMClient(ImageLLMClient):
    """
    Qwen2.5-VL-7B-Instruct client using Hugging Face Inference API.
    Extracts calendar events from images using a single-step vision-to-text process.
    Uses the HF Inference API endpoint instead of loading the model locally.
    """
    
    def __init__(self, api_token: str):
        """
        Initialize the Qwen2.5 client with HF Inference API token.
        Uses OpenAI-compatible router API at https://router.huggingface.co/v1
        
        Args:
            api_token: Hugging Face API token (from https://huggingface.co/settings/tokens)
        """
        Log.section("Qwen2.5 Client Initialization (HF Inference API)")
        self.api_token = api_token
        self.model_id = "Qwen/Qwen2.5-VL-7B-Instruct"
        # Use OpenAI-compatible router API
        self.base_url = "https://router.huggingface.co/v1"
        self.api_url = f"{self.base_url}/chat/completions"
        Log.info(f"Initialized Qwen2.5 client with HF Inference API: {self.model_id}")
        Log.info(f"Using OpenAI-compatible router API: {self.api_url}")
    
    def _validate_image(self, image: Image.Image) -> bool:
        """Validate the input image."""
        try:
            if image is None:
                Log.error("Image is None")
                return False
            width, height = image.size
            if width == 0 or height == 0:
                Log.error(f"Invalid image dimensions: {width}x{height}")
                return False
            if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
                Log.warn(f"Image too large: {width}x{height}")
            try:
                _ = image.mode
                _ = image.format
            except Exception:
                Log.error("Image appears corrupted")
                return False
            return True
        except Exception as e:
            Log.error(f"Image validation failed: {e}")
            return False
    
    def _image_to_base64(self, image: Image.Image) -> Optional[str]:
        """Convert PIL Image to base64 string for API."""
        try:
            if image.mode != 'RGB':
                image = image.convert('RGB')
            buffer = io.BytesIO()
            image.save(buffer, format='JPEG', quality=85, optimize=True)
            buffer.seek(0)
            image_bytes = buffer.getvalue()
            if len(image_bytes) > MAX_IMAGE_SIZE:
                Log.warn(f"Image size {len(image_bytes)} bytes exceeds limit, compressing...")
                buffer = io.BytesIO()
                image.save(buffer, format='JPEG', quality=60, optimize=True)
                image_bytes = buffer.getvalue()
                if len(image_bytes) > MAX_IMAGE_SIZE:
                    Log.error(f"Image too large after compression: {len(image_bytes)} bytes")
                    return None
            base64_string = base64.b64encode(image_bytes).decode('utf-8')
            Log.info(f"Image converted to base64: {len(base64_string)} chars")
            return base64_string
        except Exception as e:
            Log.error(f"Failed to convert image to base64: {e}")
            return None
    
    def _call_hf_api(self, prompt: str, image_base64: str) -> Tuple[Optional[str], Dict[str, Any]]:
        """Call Hugging Face Inference API using OpenAI-compatible format."""
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_token}"
        }
        
        # OpenAI-compatible format for HF router API
        payload = {
            "model": self.model_id,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_base64}"
                            }
                        }
                    ]
                }
            ],
            "max_tokens": 512,
            "temperature": 0.1
        }
        
        Log.info(f"Calling HF Inference API (OpenAI-compatible): {self.api_url}")
        Log.kv({"stage": "llm", "provider": "qwen25", "model": self.model_id, "status": "requesting"})
        
        try:
            response = requests.post(self.api_url, headers=headers, json=payload, timeout=60)
            Log.info(f"API response status: {response.status_code}")
            
            if response.status_code != 200:
                try:
                    error_data = response.json()
                    Log.error(f"HF Inference API error: {error_data}")
                except:
                    Log.error(f"HF Inference API error (non-JSON): {response.text[:500]}")
                
                if response.status_code == 503:
                    error_text = response.text
                    if "loading" in error_text.lower():
                        Log.warn("Model is still loading. Please wait and try again.")
                    else:
                        Log.error("Service temporarily unavailable (503)")
                elif response.status_code == 429:
                    Log.error("Rate limit exceeded. Please wait and try again.")
                elif response.status_code == 402:
                    Log.error("Payment required - model may require Pro subscription")
                
                return None, {}
            
            result = response.json()
            
            # Extract generated text from OpenAI-compatible response
            result_text = None
            if isinstance(result, dict):
                choices = result.get("choices", [])
                if choices and len(choices) > 0:
                    message = choices[0].get("message", {})
                    result_text = message.get("content", "")
            
            if not result_text:
                Log.warn("Unexpected response format from HF API")
                return None, {}
            
            # Extract token usage if available
            usage = result.get("usage", {})
            metadata = {
                "prompt_tokens": usage.get("prompt_tokens", len(prompt.split())),  # Use actual if available
                "completion_tokens": usage.get("completion_tokens", len(result_text.split())),
                "total_tokens": usage.get("total_tokens", len(prompt.split()) + len(result_text.split()))
            }
            
            Log.kv({"stage": "llm", "provider": "qwen25", "result": "success", "content_length": len(result_text)})
            return result_text.strip(), metadata
            
        except requests.exceptions.Timeout:
            Log.error("HF Inference API request timed out")
            Log.kv({"stage": "llm", "provider": "qwen25", "result": "failed", "reason": "timeout"})
            return None, {}
        except requests.exceptions.RequestException as e:
            Log.error(f"HF Inference API request failed: {e}")
            Log.kv({"stage": "llm", "provider": "qwen25", "result": "failed", "reason": "api_error", "error": str(e)})
            return None, {}
        except Exception as e:
            Log.error(f"Unexpected error during API call: {e}")
            Log.kv({"stage": "llm", "provider": "qwen25", "result": "failed", "reason": "api_unexpected_error", "error": str(e)})
            return None, {}
    
    def _parse_json_from_content(self, content: str) -> Optional[Dict[str, Any]]:
        """Parse JSON from the model's text response."""
        try:
            content_cleaned = content.strip()
            
            # Remove markdown code blocks if present
            if content_cleaned.startswith('```json'):
                content_cleaned = '\n'.join(content_cleaned.split('\n')[1:-1])
            elif content_cleaned.startswith('```'):
                content_cleaned = '\n'.join(content_cleaned.split('\n')[1:-1])
            
            # Try to find JSON object in the response
            # Look for { ... } pattern
            start_idx = content_cleaned.find('{')
            end_idx = content_cleaned.rfind('}')
            
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                content_cleaned = content_cleaned[start_idx:end_idx + 1]
            
            if content_cleaned.lower() == 'null':
                Log.info("Model explicitly returned null")
                return None
            
            data = json.loads(content_cleaned)
            
            if data is None:
                Log.info("Model returned JSON 'null'")
                return None
            
            return data
            
        except json.JSONDecodeError as e:
            Log.warn(f"Could not parse JSON from response: {content[:200]}...")
            Log.kv({"stage": "llm", "result": "failed", "reason": "json_parse_error"})
            return None
        except Exception as e:
            Log.error(f"Unexpected error parsing JSON: {e}")
            return None
    
    def extract_event(self, image: Image.Image, context: dict) -> Optional[VisionEvent]:
        """
        Extract event from image using Qwen2.5-VL-7B-Instruct via HF Inference API.
        Step 1: Image + prompt -> structured event JSON (OCR extraction).
        """
        Log.section("Qwen2.5 LLM Client (Step 1) - HF Inference API")
        
        # Validate image
        if not self._validate_image(image):
            Log.error("Image validation failed")
            return None
        
        # Convert image to base64
        base64_image = self._image_to_base64(image)
        if base64_image is None:
            Log.error("Base64 conversion failed")
            return None
        
        try:
            import datetime
            from dateutil import tz as dateutil_tz
            
            # Get current system time context
            now = datetime.datetime.now()
            local_tz = dateutil_tz.tzlocal()
            system_time_context = (
                f"- System Date: {now.strftime('%Y-%m-%d')}\n"
                f"- System Time: {now.strftime('%H:%M:%S')}\n"
                f"- System Time Zone: {str(local_tz)}\n"
                f"- Day of Week: {now.strftime('%A')}\n"
            )
            
            # Step 1: OCR extraction prompt - extract all text and potential event details
            prompt = (
                "Extract all text, conversations and potential appointment or event details from this image.\n\n"
                "**System Time Context (Current Moment):**\n"
                f"{system_time_context}\n\n"
                "**Instructions:**\n"
                "1. Extract all visible text from the image.\n"
                "2. Look for conversation exchanges or appointment details (date, time, description).\n"
                "3. Use the System Time Context to resolve relative dates/times (e.g., 'tomorrow', 'next Tuesday', 'in an hour').\n"
                "4. Identify the event title from the conversation or appointment details.\n"
                "5. Extract all participants mentioned in the conversation.\n"
                "6. Extract location if mentioned.\n"
                "7. Capture any planning context or conversation snippets that led to the event.\n\n"
                "Return a JSON object with the following fields (use null if a value is not found):\n"
                "- title: string (required)\n"
                "- date: string in YYYY-MM-DD format (required, resolved to system time zone)\n"
                "- time: string in HH:MM format (24-hour, resolved to system time zone)\n"
                "- description: string | null (formal event description)\n"
                "- participants: string[] (array of participant names)\n"
                "- location: string | null\n"
                "- planning_context: string | null (summary of how the event was planned)\n"
                "- raw_snippets: string[] (array of relevant message excerpts from the conversation)\n\n"
                "If no clear calendar event with a title and date can be extracted, return null."
            )
            
            Log.info("Processing image with Qwen2.5-VL-7B-Instruct via HF Inference API (Step 1: OCR extraction)...")
            
            # Call HF Inference API
            result_text, metadata = self._call_hf_api(prompt, base64_image)
            
            if not result_text:
                return None
            
            # Parse JSON from response
            event_data = self._parse_json_from_content(result_text)
            
            if not event_data:
                Log.info("No calendar event detected in image")
                Log.kv({"stage": "llm", "provider": "qwen25", "step": "1_OCR", "result": "no_event"})
                return None
            
            # Create VisionEvent from parsed data
            vision_event = VisionEvent(
                title=event_data.get('title'),
                date=event_data.get('date'),
                time=event_data.get('time'),
                description=event_data.get('description'),
                participants=event_data.get('participants', []),
                location=event_data.get('location'),
                planning_context=event_data.get('planning_context'),
                raw_snippets=event_data.get('raw_snippets', [])
            )
            
            if not vision_event.is_valid():
                Log.warn(f"Extracted event is invalid (missing required fields): {event_data}")
                Log.kv({"stage": "llm", "provider": "qwen25", "step": "1_OCR", "result": "failed", "reason": "invalid_event"})
                return None
            
            Log.info(f"Event extracted: title={vision_event.title}, date={vision_event.date}, time={vision_event.time}")
            Log.kv({
                "stage": "llm",
                "provider": "qwen25",
                "step": "1_OCR",
                "result": "success",
                "event_title": vision_event.title,
                "event_date": vision_event.date,
                "event_time": vision_event.time
            })
            
            return vision_event
            
        except Exception as e:
            Log.error(f"Error extracting event with Qwen2.5: {e}")
            Log.kv({"stage": "llm", "provider": "qwen25", "step": "1_OCR", "result": "failed", "error": str(e)})
            return None

# --- PHI-4 MULTIMODAL CLIENT (4-STEP PIPELINE) ---

class Phi4mmImageLLMClient(ImageLLMClient):
    """
    Phi-4-multimodal-instruct client using Hugging Face Inference API.
    Executes a 4-step pipeline designed to extract calendar events:
    1.  (Vision)  Image -> Raw OCR text
    2.  (Text)    Raw text -> Structured Speaker: Message log
    3.  (Text)    Structured log -> Planning Context (JSON)
    4.  (Text)    Planning Context + System time -> Final Event (JSON)
    Uses the same prompts as OpenAIImageLLMClient.
    """
    
    def __init__(self, api_token: Optional[str] = None):
        """
        Initialize the Phi-4-multimodal client with Hugging Face Inference API.
        
        Args:
            api_token: Hugging Face API token (optional, can use HF_TOKEN env var)
        """
        Log.section("Phi-4 Multimodal Client Initialization (HF Inference API)")
        import os
        
        self.model_id = "microsoft/Phi-4-multimodal-instruct"
        # Try router API format: https://router.huggingface.co/hf-inference/{model_id}
        self.api_url = f"https://router.huggingface.co/hf-inference/{self.model_id}"
        
        # Get API token from parameter or environment variable
        self.api_token = api_token or os.getenv("HF_API_TOKEN") or os.getenv("HUGGINGFACE_API_TOKEN")
        
        if not self.api_token:
            Log.warn("No Hugging Face API token provided. API calls may fail or be rate-limited.")
            Log.warn("Set HF_TOKEN or HUGGINGFACE_API_TOKEN environment variable, or pass api_token to __init__")
        else:
            Log.info("Hugging Face API token found")
        
        Log.info(f"Using Hugging Face Inference API: {self.api_url}")
    
    def _validate_image(self, image: Image.Image) -> bool:
        """Validate the input image."""
        try:
            if image is None:
                Log.error("Image is None")
                return False
            width, height = image.size
            if width == 0 or height == 0:
                Log.error(f"Invalid image dimensions: {width}x{height}")
                return False
            if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
                Log.warn(f"Image too large: {width}x{height}")
            try:
                _ = image.mode
                _ = image.format
            except Exception:
                Log.error("Image appears corrupted")
                return False
            return True
        except Exception as e:
            Log.error(f"Image validation failed: {e}")
            return False
    
    def _parse_json_from_content(self, content: str, step_name: str) -> Optional[Dict[str, Any]]:
        """Parse JSON from the model's text response."""
        Log.info(f"Parsing JSON for Step: {step_name}...")
        try:
            content_cleaned = content.strip()
            
            # Remove markdown code blocks if present
            if content_cleaned.startswith('```json'):
                content_cleaned = '\n'.join(content_cleaned.split('\n')[1:-1])
            elif content_cleaned.startswith('```'):
                content_cleaned = '\n'.join(content_cleaned.split('\n')[1:-1])
            
            # Try to find JSON object in the response
            start_idx = content_cleaned.find('{')
            end_idx = content_cleaned.rfind('}')
            
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                content_cleaned = content_cleaned[start_idx:end_idx + 1]
            
            if content_cleaned.lower() == 'null':
                Log.info(f"Model explicitly returned null ({step_name})")
                return None
            
            data = json.loads(content_cleaned)
            
            if data is None:
                Log.info(f"Model returned JSON 'null' ({step_name})")
                return None
            
            return data
            
        except json.JSONDecodeError:
            Log.warn(f"Could not parse JSON from response ({step_name}): {content[:200]}...")
            Log.kv({"stage": "llm", "step": step_name, "result": "failed", "reason": "json_parse_error"})
            return None
        except Exception as e:
            Log.error(f"Unexpected error parsing JSON ({step_name}): {e}")
            return None
    
    def _image_to_base64(self, image: Image.Image) -> Optional[str]:
        """Convert PIL Image to base64 string for HF Inference API."""
        try:
            if image.mode != 'RGB':
                image = image.convert('RGB')
            buffer = io.BytesIO()
            image.save(buffer, format='JPEG', quality=85, optimize=True)
            buffer.seek(0)
            image_bytes = buffer.getvalue()
            base64_string = base64.b64encode(image_bytes).decode('utf-8')
            Log.info(f"Image converted to base64: {len(base64_string)} chars")
            return base64_string
        except Exception as e:
            Log.error(f"Failed to convert image to base64: {e}")
            return None
    
    def _call_model(self, image: Optional[Image.Image], prompt: str, step_name: str, max_new_tokens: int = 512, temperature: float = 0.1) -> Tuple[Optional[str], Dict[str, Any]]:
        """Helper function to call the Phi-4 model via HF Inference API."""
        Log.info(f"Calling Phi-4 model via HF Inference API (Step: {step_name})...")
        Log.kv({"stage": "llm", "step": step_name, "provider": "phi4mm", "model": self.model_id, "status": "requesting"})
        
        try:
            # Prepare headers
            headers = {"Content-Type": "application/json"}
            if self.api_token:
                headers["Authorization"] = f"Bearer {self.api_token}"
            
            # Prepare payload for HF Inference API
            if image is not None:
                # Vision step: include image as base64
                base64_image = self._image_to_base64(image)
                if base64_image is None:
                    Log.error(f"Failed to convert image to base64 ({step_name})")
                    return None, {}
                
                # HF Inference API format for multimodal models
                payload = {
                    "inputs": {
                        "text": prompt,
                        "image": base64_image
                    },
                    "parameters": {
                        "max_new_tokens": max_new_tokens,
                        "temperature": temperature
                    }
                }
            else:
                # Text-only step: no image
                # For text-only, HF API can accept just the prompt string or a dict with parameters
                payload = {
                    "inputs": prompt,
                    "parameters": {
                        "max_new_tokens": max_new_tokens,
                        "temperature": temperature
                    }
                }
            
            # Make API request
            response = requests.post(self.api_url, headers=headers, json=payload, timeout=60)
            
            Log.info(f"API response status (Step {step_name}): {response.status_code}")
            
            # Handle rate limiting (HF API returns 503 when model is loading)
            if response.status_code == 503:
                # Model might be loading, wait and retry once
                Log.warn(f"Model is loading (Step {step_name}), waiting 10 seconds...")
                import time
                time.sleep(10)
                response = requests.post(self.api_url, headers=headers, json=payload, timeout=60)
                Log.info(f"Retry API response status (Step {step_name}): {response.status_code}")
            
            if response.status_code != 200:
                try:
                    error_data = response.json()
                    Log.error(f"HF Inference API error ({step_name}): {error_data}")
                except:
                    Log.error(f"HF Inference API error ({step_name}, non-JSON): {response.text[:500]}")
                response.raise_for_status()
            
            result = response.json()
            
            # Extract generated text from response
            # HF API response format can vary, handle common cases
            if isinstance(result, list) and len(result) > 0:
                # Response is a list with dict containing "generated_text"
                result_text = result[0].get("generated_text", "")
            elif isinstance(result, dict):
                # Response is a dict with "generated_text" or similar
                result_text = result.get("generated_text", result.get("text", ""))
            elif isinstance(result, str):
                # Response is directly a string
                result_text = result
            else:
                Log.error(f"Unexpected response format from HF API ({step_name}): {result}")
                return None, {}
            
            # Clean up the response text
            result_text = result_text.strip()
            
            # Remove the prompt if it's included in the response
            if prompt in result_text:
                result_text = result_text.split(prompt)[-1].strip()
            
            if not result_text:
                Log.warn(f"Empty response from Phi-4 model ({step_name})")
                Log.kv({"stage": "llm", "step": step_name, "result": "failed", "reason": "empty_response"})
                return None, {}
            
            # Log the response
            if len(result_text) < 100:
                Log.info(f"Model response ({step_name}): {result_text}")
            else:
                Log.info(f"Model call successful (Step: {step_name}). Content length: {len(result_text)}")
            
            # Estimate token usage (rough approximation)
            usage = {
                "prompt_tokens": len(prompt.split()),  # Rough word count
                "completion_tokens": len(result_text.split()),  # Rough word count
                "total_tokens": len(prompt.split()) + len(result_text.split())
            }
            
            Log.kv({"stage": "llm", "step": step_name, "result": "success", "content_length": len(result_text)})
            return result_text.strip(), usage
            
        except requests.exceptions.RequestException as e:
            Log.error(f"HF Inference API request failed ({step_name}): {e}")
            Log.kv({"stage": "llm", "step": step_name, "result": "failed", "reason": "api_error", "error": str(e)})
            return None, {}
        except Exception as e:
            Log.error(f"Unexpected error during HF API call ({step_name}): {e}")
            Log.kv({"stage": "llm", "step": step_name, "result": "failed", "reason": "api_unexpected_error", "error": str(e)})
            return None, {}
    
    def extract_event(self, image: Image.Image, context: dict) -> Optional[VisionEvent]:
        """
        Extract event using a 4-step Phi-4 Multimodal process.
        Uses the same prompts as OpenAIImageLLMClient.
        """
        Log.section("Phi-4 Multimodal LLM Client (4-Step)")
        
        # Setup model output logging (same as OpenAI client)
        try:
            primary_log_path = Log.get_log_path()
            Log.info(f"Primary log file: {primary_log_path}")
            model_output_log_path = Path(primary_log_path).parent / f"screencal_modeloutput_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
            Log.info(f"Model output log file: {model_output_log_path}")
        except Exception as path_e:
            Log.error(f"Failed to create model output log path: {path_e}")
            model_output_log_path = None
        
        def write_model_output(section_title: str, content: str):
            if not model_output_log_path:
                return
            try:
                with open(model_output_log_path, 'a', encoding='utf-8') as model_log_file:
                    model_log_file.write(f"===== {section_title} =====\n")
                    if content:
                        model_log_file.write(content)
                        if not content.endswith("\n"):
                            model_log_file.write("\n")
                    else:
                        model_log_file.write("(empty)\n")
                    model_log_file.write("\n")
            except Exception as log_error:
                Log.warn(f"Failed to write model output log ({section_title}): {log_error}")
        
        def format_usage_for_log(usage: Dict[str, Any]) -> str:
            if not usage:
                return "prompt_tokens: unknown\ncompletion_tokens: unknown\ntotal_tokens: unknown"
            prompt_tokens = usage.get("prompt_tokens", "unknown")
            completion_tokens = usage.get("completion_tokens", "unknown")
            total_tokens = usage.get("total_tokens", "unknown")
            return (
                f"prompt_tokens: {prompt_tokens}\n"
                f"completion_tokens: {completion_tokens}\n"
                f"total_tokens: {total_tokens}"
            )
        
        # --- PRE-FLIGHT CHECKS ---
        if not self._validate_image(image):
            Log.error("Image validation failed")
            return None
        
        # Convert image to RGB if needed
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # --- STEP 1: VISION -> RAW OCR TEXT ---
        # Same prompt as OpenAIImageLLMClient
        prompt_step_1_ocr = (
            "Transcribe every piece of legible text visible in this screenshot exactly as it appears.\n"
            "Output a plain text transcript in chronological reading order, one message per line where possible.\n"
            "Do not add speaker labels, commentary, or extra formatting—just the raw text as printed on screen."
        )
        
        raw_text_dump, step1_usage = self._call_model(image, prompt_step_1_ocr, "1_RawOCR", max_new_tokens=1500, temperature=0.1)
        
        write_model_output("STEP 1 - RAW OCR", raw_text_dump or "(empty)")
        write_model_output("STEP 1 - TOKEN USAGE", format_usage_for_log(step1_usage))
        if not raw_text_dump:
            return None
        
        # --- STEP 2: RAW TEXT -> STRUCTURED LOG ---
        # Same prompt as OpenAIImageLLMClient
        prompt_step_2_structure = (
            "You will receive plain text copied directly from a chat transcript. "
            "Rewrite it into a structured conversation log where each line follows the format:\n"
            "`Speaker Name: Message text`\n\n"
            "Rules:\n"
            "- Preserve the chronological order.\n"
            "- Use the speaker names exactly as presented in the text. If a speaker name is not explicit, infer a reasonable label (e.g. 'Me', 'Unknown') based on the wording, but never invent new content.\n"
            "- Keep the original message wording; do not paraphrase or censor.\n"
            "- Remove duplicate timestamps or UI boilerplate if present.\n"
            "- Return only the structured conversation log."
        )
        step_2_prompt_text = (
            f"Raw chat text:\n\"\"\"\n{raw_text_dump}\n\"\"\"\n\n{prompt_step_2_structure}"
        )
        
        structured_conversation_log, step2_structure_usage = self._call_model(None, step_2_prompt_text, "2_StructureLog", max_new_tokens=1500, temperature=0.1)
        write_model_output("STEP 2 - STRUCTURED LOG", structured_conversation_log or "(empty)")
        write_model_output("STEP 2 - TOKEN USAGE", format_usage_for_log(step2_structure_usage))
        if not structured_conversation_log:
            return None
        
        # --- STEP 3: STRUCTURED LOG -> PLANNING CONTEXT (JSON) ---
        # Same prompt as OpenAIImageLLMClient
        prompt_step_3_context = (
            f"Analyze the following conversation log. Your task is to find a *single, clearly confirmed* calendar event.\n\n"
            f"**CRITICAL RULES:**\n"
            f"1.  A confirmed event requires a clear **Proposal** (e.g., 'Let's meet at 5?') and a clear, *recent* **Confirmation** (e.g., 'Ok!', 'Sounds good').\n"
            f"2.  The Confirmation *must* happen chronologically *after* the Proposal and be *close in time*. A message at 9 PM is **NOT** a reply to a message at 1 PM.\n"
            f"3.  If you see declining messages (e.g., 'I can't', 'impossible', 'short notice pe') after a proposal, that proposal is **NOT** confirmed.\n"
            f"4.  If multiple plans are discussed, only extract the *one* that is most clearly confirmed by participants.\n\n"
            f"**Conversation Log:**\n"
            f"\"\"\"\n"
            f"{structured_conversation_log}\n"
            f"\"\"\"\n\n"
            f"**Your Task:**\n"
            f"First, reason step-by-step (in your head): 1. List all proposals. 2. Check each for a *recent* confirmation. 3. Filter out any declined or unconfirmed proposals.\n"
            f"Then, return a JSON object *only for the one confirmed plan* with the following fields:\n"
            f"- all_participants: string[] (An array of all unique speaker names from the *entire* log. Example: [\"Alice\", \"Bob\", \"Me\"])\n"
            f"- relevant_snippets: string[] (An array of the *exact* log lines (e.g., \"Speaker: Message\") for the *confirmed* proposal and its *confirmation*. Do not include unrelated small talk or other proposals.)\n"
            f"- planning_summary: string (A 1-2 sentence summary of the *confirmed* planning process. Example: \"Alice proposed a coffee meeting for tomorrow, 'Me' suggested 10am, and Alice confirmed.\")\n\n"
            "If no event is clearly *proposed and confirmed* in close chronological order, return null."
        )
        
        planning_context_json_str, step3_usage = self._call_model(None, prompt_step_3_context, "3_Context", max_new_tokens=1000, temperature=0.0)
        write_model_output("STEP 3 - CONTEXT (RAW)", planning_context_json_str or "(empty)")
        write_model_output("STEP 3 - TOKEN USAGE", format_usage_for_log(step3_usage))
        if not planning_context_json_str:
            return None
        
        planning_context_data = self._parse_json_from_content(planning_context_json_str, "3_Context")
        write_model_output("STEP 3 - CONTEXT (PARSED)", json.dumps(planning_context_data, indent=2) if planning_context_data else "null")
        if not planning_context_data:
            Log.info("No event planning context found in log.")
            Log.kv({"stage": "llm", "step": 3, "result": "no_event"})
            return None
        
        # --- STEP 4: CONTEXT + SYSTEM TIME -> FINAL EVENT (JSON) ---
        # Same prompt as OpenAIImageLLMClient
        now = datetime.datetime.now()
        local_tz = dateutil_tz.tzlocal()
        system_time_context = (
            f"- System Date: {now.strftime('%Y-%m-%d')}\n"
            f"- System Time: {now.strftime('%H:%M:%S')}\n"
            f"- System Time Zone: {str(local_tz)}\n"
            f"- Day of Week: {now.strftime('%A')}\n"
        )
        
        prompt_step_4_extraction = (
            f"You are an event creation assistant. Your task is to create a calendar event JSON object based on the provided system time and the planning context.\n\n"
            f"**System Time Context (Current Moment):**\n"
            f"{system_time_context}\n"
            f"**Planning Context from Chat:**\n"
            f"\"\"\"\n"
            f"{json.dumps(planning_context_data, indent=2)}\n"
            f"\"\"\"\n\n"
            f"**Instructions:**\n"
            f"1.  Use the `System Time Context` to resolve all relative dates/times (e.g., \"tomorrow\", \"next Tuesday\", \"in an hour\").\n"
            f"2.  The event `title` should be based on the snippets (e.g., \"Coffee Meeting\", \"Project Sync\").\n"
            f"3.  Return the `date` in \"YYYY-MM-DD\" format, resolved to the system time zone.\n"
            f"4.  Return the `time` in \"HH:MM\" (24-hour) format, resolved to the system time zone.\n"
            f"5.  Use the `planning_summary` from the context for the `planning_context` field.\n"
            f"6.  Pass through `all_participants` and `relevant_snippets` directly.\n"
            f"7.  The `description` field is for a *formal* description of the event (e.g., \"Discuss Q3 projections\"), if one is mentioned. If not, leave it null.\n\n"
            f"Return a single JSON object with the following fields (use null if a value is not found):\n"
            f"- title: string\n"
            f"- date: string (YYYY-MM-DD)\n"
            f"- time: string (HH:MM)\n"
            f"- description: string | null\n"
            f"- participants: string[]\n"
            f"- location: string | null\n"
            f"- planning_context: string\n"
            f"- raw_snippets: string[]\n\n"
            "If no clear event with a title and date can be extracted, return null."
        )
        
        final_event_json_str, step4_usage = self._call_model(None, prompt_step_4_extraction, "4_Extraction", max_new_tokens=1000, temperature=0.0)
        write_model_output("STEP 4 - EXTRACTION (RAW)", final_event_json_str or "(empty)")
        write_model_output("STEP 4 - TOKEN USAGE", format_usage_for_log(step4_usage))
        if not final_event_json_str:
            return None
        
        event_data = self._parse_json_from_content(final_event_json_str, "4_Extraction")
        write_model_output("STEP 4 - EXTRACTION (PARSED)", json.dumps(event_data, indent=2) if event_data else "null")
        if not event_data:
            Log.info("Could not extract a final event.")
            Log.kv({"stage": "llm", "step": 4, "result": "no_event"})
            return None
        
        # --- FINAL VALIDATION & CREATION ---
        try:
            vision_event = VisionEvent(
                title=event_data.get('title'),
                date=event_data.get('date'),
                time=event_data.get('time'),
                description=event_data.get('description'),
                participants=event_data.get('participants', []),
                location=event_data.get('location'),
                planning_context=event_data.get('planning_context'),
                raw_snippets=event_data.get('raw_snippets', [])
            )
            
            if not vision_event.is_valid():
                Log.warn(f"Extracted event is invalid (missing title or date): {event_data}")
                Log.kv({"stage": "llm", "step": 4, "result": "failed", "reason": "invalid_event", "data": str(event_data)})
                return None
            
            Log.info(f"Event extracted: title={vision_event.title}, date={vision_event.date}, time={vision_event.time}")
            Log.kv({"stage": "llm", "step": 4, "result": "success", "event_title": vision_event.title, "event_date": vision_event.date})
            return vision_event
            
        except Exception as e:
            Log.error(f"Unexpected error creating final VisionEvent: {e}")
            Log.kv({"stage": "llm", "step": 4, "result": "failed", "reason": "final_creation_error", "error": str(e)})
            return None

# (Keep get_llm_client function unchanged)
def get_llm_client() -> ImageLLMClient:
    """
    Factory function to get the appropriate LLM client.
    
    Token Loading Priority:
    1. Embedded tokens from app bundle Resources/ (when running as .app)
       - HF_TOKEN file for Hugging Face token
       - apiKey file for OpenAI API key
    2. Environment variables (for development)
       - HF_API_TOKEN or HUGGINGFACE_API_TOKEN
       - apiKey
    3. Default behavior:
       - If HF token available → Qwen2.5-VL-7B-Instruct (default)
       - Else if OpenAI key available → OpenAI
       - Else → Stub client
    
    Environment variables (override defaults):
    - USE_STUB: Use stub client (offline testing)
    - USE_STUB_NOEVENT: Use stub client that returns no event
    - USE_LLAMA32: Use Llama-3.2-11B-Vision client (Hugging Face Inference API)
    - USE_QWEN25: Use Qwen2.5-VL-7B-Instruct client (Qwen via Hugging Face)
    - USE_PHI4MM: Use Phi-4-multimodal-instruct client (Phi-4 via Hugging Face Inference API)
    - USE_PADDLEOCR: Use PaddleOCR + OpenAI hybrid (bypasses image safety filters)
    - apiKey: OpenAI API key (fallback if no HF token)
    - HF_API_TOKEN or HUGGINGFACE_API_TOKEN: Hugging Face API token (default if available)
    """
    import os
    
    use_stub_noevent = os.getenv("USE_STUB_NOEVENT")
    if use_stub_noevent:
        Log.info("USE_STUB_NOEVENT flag set - using stub client (no event detected)")
        return StubImageLLMClient_NoEventDetected()
    
    use_stub = os.getenv("USE_STUB")
    if use_stub:
        Log.info("USE_STUB flag set - using stub client")
        return StubImageLLMClient()
    
    use_llama32 = os.getenv("USE_LLAMA32")
    if use_llama32:
        Log.info("USE_LLAMA32 flag set - using Llama-3.2-11B-Vision client (HF Inference API)")
        api_token = os.getenv("HF_API_TOKEN") or os.getenv("HUGGINGFACE_API_TOKEN")
        return Llama32ImageLLMClient(api_token=api_token)
    
    use_qwen25 = os.getenv("USE_QWEN25")
    if use_qwen25:
        hf_token = os.getenv("HF_API_TOKEN") or os.getenv("HUGGINGFACE_API_TOKEN")
        if not hf_token:
            Log.error("USE_QWEN25 flag set but HF_API_TOKEN or HUGGINGFACE_API_TOKEN not found")
            Log.error("Please set HF_API_TOKEN environment variable with your Hugging Face API token")
            return StubImageLLMClient()
        Log.info("USE_QWEN25 flag set - using Qwen2.5-VL-7B-Instruct client via HF Inference API")
        return Qwen25ImageLLMClient(hf_token)
    
    use_phi4mm = os.getenv("USE_PHI4MM")
    if use_phi4mm:
        Log.info("USE_PHI4MM flag set - using Phi-4-multimodal-instruct client (HF Inference API)")
        # API token is read from environment variables in Phi4mmImageLLMClient.__init__
        return Phi4mmImageLLMClient()
    
    # Try to get tokens from embedded bundle first, then environment variables
    # Default to Qwen if HF token is available, otherwise use OpenAI if apiKey exists
    hf_token = _get_bundled_hf_token()
    if not hf_token:
        hf_token = os.getenv("HF_API_TOKEN") or os.getenv("HUGGINGFACE_API_TOKEN")
    
    api_key = _get_bundled_api_key()
    if not api_key:
        api_key = os.getenv("apiKey")
    
    # Default to Qwen if HF token is available
    if hf_token:
        Log.info("Hugging Face token found - using Qwen2.5-VL-7B-Instruct client (default)")
        return Qwen25ImageLLMClient(hf_token)
    elif api_key:
        Log.info("API key found - using OpenAI client")
        return OpenAIImageLLMClient(api_key)
    else:
        Log.info("No API key or HF token - using stub client")
        return StubImageLLMClient()
