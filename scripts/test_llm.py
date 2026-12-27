
"""Test NVIDIA NIM through OpenAI and LiteLLM."""

import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

KEY = os.getenv("NVIDIA_NIM_API_KEY")
MODEL = os.getenv("MODEL")
BASE_URL = os.getenv(
    "LLM_BASE_URL",
    "https://integrate.api.nvidia.com/v1",
)

if not KEY:
    raise SystemExit("ERROR: NVIDIA_NIM_API_KEY is missing from .env")

if not MODEL:
    raise SystemExit("ERROR: MODEL is missing from .env")

RAW_MODEL = MODEL.removeprefix("nvidia_nim/")

MESSAGES = [
    {
        "role": "user",
        "content": "Reply with exactly: DEVA connection successful."
    }
]

print("Model:", RAW_MODEL)
print("\nTesting OpenAI connection...")

# Test 1: Direct NVIDIA API connection
try:
    client = OpenAI(
        base_url=BASE_URL,
        api_key=KEY,
        timeout=90,
    )

    response = client.chat.completions.create(
        model=RAW_MODEL,
        messages=MESSAGES,
        temperature=0.3,
        max_tokens=100,
    )

    print("[OpenAI] SUCCESS")
    print("Response:", response.choices[0].message.content)

except Exception as e:
    print("[OpenAI] FAILED")
    print(type(e).__name__, str(e))


print("\nTesting LiteLLM connection...")

# Test 2: LiteLLM connection (used by CrewAI)
try:
    import litellm

    response = litellm.completion(
        model=MODEL,
        messages=MESSAGES,
        api_key=KEY,
        api_base=BASE_URL,
        temperature=0.3,
        max_tokens=100,
        timeout=90,
    )

    print("[LiteLLM] SUCCESS")
    print("Response:", response.choices[0].message.content)

except Exception as e:
    print("[LiteLLM] FAILED")
    print(type(e).__name__, str(e))
