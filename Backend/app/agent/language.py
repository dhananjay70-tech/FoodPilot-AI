"""Which language/style the user is writing in: 'en', 'hi' or 'hinglish'.

Deliberately simple: the model does the understanding. This only keeps the
reply style stable and lets the client pick a matching voice.
"""

import re

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_WORD = re.compile(r"[a-z]+")

# Roman-script Hindi words that are not also common English words
_HINDI = frozenset("""
mujhe mujhko hai hain hoon karna karo kardo karein chahiye chahie mein andar
aur nahi nahin kya kitna kitne kitni dikhao dikhaiye dikha batao bataiye wala
wali wale mera meri mere aap aapke sirf bhi yeh woh kuch khana paas chahta
chahti daal daalo rupaye kahan kaha accha acha theek haan liye dena dijiye
lijiye mangwa mangao krdo kr
""".split())

# say nothing about the language: keep whatever was in use
_NEUTRAL = frozenset("""
yes yeah yep ok okay sure no confirm confirmed cancel stop wait thanks veg
nonveg jain pizza dosa biryani paneer
""".split())

INSTRUCTIONS = {
    "en": "Write this reply in English.",
    "hi": ("Write this reply in Hindi using the Devanagari script "
           "(हिन्दी), not Roman letters. Dish and restaurant names may stay "
           "in English."),
    "hinglish": ("Write this reply in natural Hinglish (Hindi and English "
                 "mixed) using Roman letters, not Devanagari."),
}


def detect(text: str, previous: str = "en") -> str:
    if _DEVANAGARI.search(text or ""):
        # speech-to-text writes mixed speech as "मुझे pizza order करना है":
        # two or more English words make it Hinglish
        latin = re.findall(r"[A-Za-z]{2,}", text)
        return "hinglish" if len(latin) >= 2 else "hi"
    words = _WORD.findall((text or "").lower())
    if any(w in _HINDI for w in words):
        return "hinglish"
    if len([w for w in words if w not in _NEUTRAL]) >= 2:
        return "en"
    return previous


def instruction(language: str) -> str:
    return (
        "\n\nLANGUAGE: " + INSTRUCTIONS[language] + " This follows the "
        "user's latest message and overrides the language or script of "
        "earlier replies. Always pass tool arguments in English/Latin script (for "
        "example query 'paneer pizza')."
    )
