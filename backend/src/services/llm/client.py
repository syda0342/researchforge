"""
Multi-Provider LLM Client: Groq (primary) → Groq key 2 (secondary) → Gemini (fallback)
"""
import os
import time
from typing import List, Dict
from dotenv import load_dotenv
from langsmith import traceable

load_dotenv()

os.environ["LANGCHAIN_TRACING_V2"] = os.getenv("LANGSMITH_TRACING", "true")
os.environ["LANGCHAIN_API_KEY"]    = os.getenv("LANGSMITH_API_KEY", "")
os.environ["LANGCHAIN_PROJECT"]    = os.getenv("LANGSMITH_PROJECT", "ResearchForge-Phase0")

GROQ_KEY   = os.getenv("GROQ_API_KEY")
GROQ_KEY_2 = os.getenv("GROQ_API_KEY_2")
GOOGLE_KEY = os.getenv("GOOGLE_API_KEY")

# ── Primary Groq ──────────────────────────────────────────────────────────────
groq_available = False
groq_client    = None
if GROQ_KEY:
    try:
        from groq import Groq
        groq_client    = Groq(api_key=GROQ_KEY)
        groq_available = True
        print("✅ Groq initialized (PRIMARY)")
    except ImportError:
        print("⚠️ Groq not installed. Run: pip install groq")

# ── Secondary Groq ────────────────────────────────────────────────────────────
groq_available_2 = False
groq_client_2    = None
if GROQ_KEY_2:
    try:
        from groq import Groq
        groq_client_2    = Groq(api_key=GROQ_KEY_2)
        groq_available_2 = True
        print("✅ Groq initialized (SECONDARY)")
    except ImportError:
        pass

# ── Groq Vision ───────────────────────────────────────────────────────────────
groq_vision_available = False
groq_vision_client    = None
GROQ_VISION_KEY = os.getenv("GROQ_VISION_KEY")
if GROQ_VISION_KEY:
    try:
        from groq import Groq
        groq_vision_client    = Groq(api_key=GROQ_VISION_KEY)
        groq_vision_available = True
        print("✅ Groq Vision initialized (VISION)")
    except ImportError:
        pass

# ── Gemini ────────────────────────────────────────────────────────────────────
gemini_available = False
gemini_client    = None
if GOOGLE_KEY:
    try:
        from google import genai
        gemini_client    = genai.Client(api_key=GOOGLE_KEY)
        gemini_available = True
        print("✅ Gemini initialized (FALLBACK + VISION)")
    except ImportError:
        print("⚠️ New Gemini not installed. Run: pip install google-genai")


def _groq_call(client, messages, temperature, max_tokens):
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens
    )
    return response.choices[0].message.content


def _gemini_call(messages, temperature, max_tokens):
    parts = []
    for msg in messages:
        role    = msg["role"]
        content = msg["content"]
        if role == "system":
            parts.append(f"Instructions: {content}")
        elif role == "user":
            parts.append(content)
        elif role == "assistant":
            parts.append(f"Assistant: {content}")

    response = gemini_client.models.generate_content(
        model="models/gemini-2.0-flash",
        contents="\n\n".join(parts),
        config={
            "temperature":       temperature,
            "max_output_tokens": max_tokens,
        }
    )
    return response.text


@traceable(name="llm_chat", run_type="llm", tags=["multi-provider"])
def chat(
    messages:    List[Dict[str, str]],
    temperature: float = 0.1,
    max_tokens:  int   = 1200,
    **kwargs
) -> str:
    """
    Priority: Groq primary → Groq secondary → Gemini → Error
    Only falls through on 429 rate limit, not other errors.
    """

    # ── 1. Primary Groq ───────────────────────────────────────────
    if groq_available and groq_client:
        try:
            return _groq_call(groq_client, messages, temperature, max_tokens)
        except Exception as e:
            err = str(e)
            if "429" in err or "rate_limit" in err.lower():
                print("⚠️ Groq primary rate limited → trying secondary key")
            else:
                print(f"⚠️ Groq primary failed: {err[:80]} → trying secondary")

    # ── 2. Secondary Groq ─────────────────────────────────────────
    if groq_available_2 and groq_client_2:
        try:
            return _groq_call(groq_client_2, messages, temperature, max_tokens)
        except Exception as e:
            err = str(e)
            if "429" in err or "rate_limit" in err.lower():
                print("⚠️ Groq secondary rate limited → trying Gemini")
            else:
                print(f"⚠️ Groq secondary failed: {err[:80]} → trying Gemini")

    # ── 3. Gemini ─────────────────────────────────────────────────
    if gemini_available and gemini_client:
        try:
            return _gemini_call(messages, temperature, max_tokens)
        except Exception as e:
            err = str(e)
            if "429" in err:
                raise Exception("All providers rate limited. Please wait 1 minute.")
            raise Exception(f"Gemini failed: {err[:100]}")

    raise Exception("No LLM providers available!")


def vision_analyze(image_bytes: bytes, prompt: str) -> str:
    import io, base64
    from PIL import Image

    pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    buf       = io.BytesIO()
    pil_image.save(buf, format="JPEG", quality=85)
    img_b64   = base64.b64encode(buf.getvalue()).decode()

    if groq_vision_available and groq_vision_client:
        try:
            response = groq_vision_client.chat.completions.create(
                model="meta-llama/llama-4-scout-17b-16e-instruct",
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text",      "text": prompt},
                        {"type": "image_url", "image_url": {
                            "url": f"data:image/jpeg;base64,{img_b64}"
                        }}
                    ]
                }],
                temperature=0.3,
                max_tokens=150
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"      ⚠️  Groq vision failed: {str(e)[:60]}")


if __name__ == "__main__":
    print("🧪 Testing multi-provider client...\n")
    try:
        response = chat(
            [{"role": "user", "content": "Say 'Working!' in 2 words."}],
            temperature=0
        )
        print(f"✅ Text: {response}")
    except Exception as e:
        print(f"❌ Text failed: {e}")

    if gemini_available:
        print("\n✅ Vision support available!")
    else:
        print("\n⚠️ Vision not available")
