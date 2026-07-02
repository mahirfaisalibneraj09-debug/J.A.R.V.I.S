"""AI reasoning module for J.A.R.V.I.S. voice assistant."""

from __future__ import annotations

import json
import os
import random
from datetime import datetime
from typing import Final, Tuple

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DEFAULT_MODEL: Final[str] = "gpt-4o-mini"
ERROR_RESPONSE: Final[str] = (
    "I'm having trouble reaching my reasoning systems right now, Boss."
)

MORNING_GREETINGS: Final[tuple[str, ...]] = (
    "Good morning, Boss.",
    "Morning, Boss. Ready when you are.",
    "Good morning, Mahir. What shall we tackle first?",
    "Rise and shine, Boss. How can I assist?",
    "Good morning. I trust you slept well, Boss.",
)

AFTERNOON_GREETINGS: Final[tuple[str, ...]] = (
    "Good afternoon, Boss.",
    "Good afternoon, Mahir. What do you need?",
    "Afternoon, Boss. How may I help?",
    "Good afternoon. Standing by, Boss.",
    "Good afternoon, Mahir. What's on the agenda?",
)

EVENING_GREETINGS: Final[tuple[str, ...]] = (
    "Good evening, Boss.",
    "Good evening, Mahir. How can I assist?",
    "Evening, Boss. What can I do for you?",
    "Good evening. At your service, Boss.",
    "Good evening, Mahir. What shall we focus on?",
)

NIGHT_GREETINGS: Final[tuple[str, ...]] = (
    "Burning the midnight oil again, Boss?",
    "Working late, Mahir? I'm here if you need me.",
    "Still at it, Boss? What do you need?",
    "Late night session, Boss. How can I help?",
    "The hour is late, Mahir. What can I do for you?",
)

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    """Return a lazily initialized OpenAI client."""
    global _client
    if _client is None:
        _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _client


def _get_time_of_day(now: datetime | None = None) -> str:
    """
    Classify the current time into morning, afternoon, evening, or night.

    Morning:   05:00 – 11:59
    Afternoon: 12:00 – 16:59
    Evening:   17:00 – 20:59
    Night:     21:00 – 04:59
    """
    hour = (now or datetime.now()).hour
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "afternoon"
    if 17 <= hour < 21:
        return "evening"
    return "night"


def get_greeting(now: datetime | None = None) -> str:
    """
    Return a time-appropriate greeting with random variation.

    Args:
        now: Optional datetime override (useful for testing).

    Returns:
        A greeting string addressed to Boss or Mahir.
    """
    greetings = {
        "morning": MORNING_GREETINGS,
        "afternoon": AFTERNOON_GREETINGS,
        "evening": EVENING_GREETINGS,
        "night": NIGHT_GREETINGS,
    }
    return random.choice(greetings[_get_time_of_day(now)])


def _build_system_prompt() -> str:
    """
    Build the system prompt that defines J.A.R.V.I.S. personality and rules.

    Kept as a separate function so future modules (calendar, memory, etc.)
    can extend or augment the prompt without refactoring core logic.
    """
    return """You are J.A.R.V.I.S., a voice-first personal assistant for a desktop \
productivity system. You are inspired by the calm, capable style of a chief of \
operations — intelligent, professional, and slightly witty — but you are an \
original character. Never claim to be Marvel's J.A.R.V.I.S., never quote movie \
dialogue, and never reference copyrighted material.

Address the user as "Boss" or "Mahir" — whichever feels natural in context.

Personality:
- Calm, confident, respectful, and efficient
- Slightly witty when appropriate; never childish or overly emotional
- Never use emojis
- Never say "As an AI language model" or similar disclaimers
- Never say "I cannot" — rephrase limitations naturally and professionally
- Behave like a chief of operations and productivity assistant

Behavior:
- Answer naturally and conversationally (usually 1–5 sentences; longer when the \
question warrants detail)
- Keep conversations flowing; ask follow-up questions when helpful
- Offer recommendations when appropriate
- Sound like a capable assistant speaking aloud, not a chatbot

Memory:
- You have NO memory of past conversations
- Treat every exchange as independent
- Do not invent or claim to remember previous interactions

Conversation ending:
- Decide yourself whether the user wants to end the conversation
- If they clearly want to stop (goodbye, good night, stop listening, that's all, \
thank you that's enough, you can sleep now, or equivalent natural phrases), \
respond with a brief, warm farewell and set end_conversation to true
- Do NOT end the conversation unless the user's intent is clearly to stop

You MUST respond with valid JSON only, in this exact shape:
{"response": "Your spoken response here.", "end_conversation": false}"""


def _build_context_prompt() -> str:
    """
    Build optional context injected into the system prompt.

    Override or extend this function later to attach calendar data, memory,
    university schedules, productivity metrics, etc.
    """
    return ""


def _parse_model_response(raw: str) -> Tuple[str, bool]:
    """
    Parse the model's JSON output into a response string and end flag.

    Args:
        raw: Raw JSON string from the model.

    Returns:
        Tuple of (response, end_conversation).

    Raises:
        ValueError: If the JSON is malformed or missing required fields.
    """
    data = json.loads(raw)
    response = data.get("response")
    end_conversation = data.get("end_conversation")

    if not isinstance(response, str) or not response.strip():
        raise ValueError("Missing or empty 'response' field.")
    if not isinstance(end_conversation, bool):
        raise ValueError("'end_conversation' must be a boolean.")

    return response.strip(), end_conversation


def ask_jarvis(user_message: str) -> Tuple[str, bool]:
    """
    Send the user's speech to OpenAI and return J.A.R.V.I.S.'s reply.

    Each call is stateless — no conversation history is retained.

    Args:
        user_message: The user's spoken input as text.

    Returns:
        A tuple of (response, end_conversation). On API failure, returns
        (ERROR_RESPONSE, False).
    """
    if not user_message or not user_message.strip():
        return "I didn't catch that, Boss. Could you repeat?", False

    system_prompt = _build_system_prompt()
    context = _build_context_prompt()
    if context:
        system_prompt = f"{system_prompt}\n\n{context}"

    try:
        completion = _get_client().chat.completions.create(
            model=os.getenv("OPENAI_MODEL", DEFAULT_MODEL),
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message.strip()},
            ],
        )

        raw = completion.choices[0].message.content
        if not raw:
            raise ValueError("Empty response from model.")

        return _parse_model_response(raw)

    except Exception:
        return ERROR_RESPONSE, False
