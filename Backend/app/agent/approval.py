"""Does the user's own message approve the pending order?

Deliberately strict: the whole message must be an approval. Anything extra
("order kar do but add a coke"), a question, or a bare "ok"/"hmm" is not.

`classify` returns:
  'explicit' - names the act ("confirm order", "हाँ, ऑर्डर कर दो")
  'bare'     - "yes"/"confirm"/"proceed": only meaningful as a typed reply to
               a confirmation question that was just asked
  None       - not an approval
"""

import re
import unicodedata

# Devanagari and Roman spelling variants -> one canonical token
_VARIANTS = {
    "हां": "haan", "हा": "haan", "han": "haan", "haa": "haan", "ha": "haan",
    "ऑर्डर": "order", "आर्डर": "order", "ओर्डर": "order", "ऑडर": "order",
    "प्लेस": "place", "कन्फर्म": "confirm", "कंफर्म": "confirm",
    "कनफर्म": "confirm",
    "कर": "kar", "दो": "do", "दें": "do", "दे": "de", "देना": "dena",
    "दीजिए": "dijiye", "दीजिये": "dijiye", "दिजिए": "dijiye",
    "दीजिएगा": "dijiye", "dijie": "dijiye", "dijiyega": "dijiye",
    "करो": "karo", "करें": "kariye", "करिए": "kariye", "करिये": "kariye",
    "कीजिए": "kariye", "कीजिये": "kariye", "kijiye": "kariye",
    "karen": "kariye",
    "प्लीज": "please", "plz": "please", "pls": "please",
    "भाई": "bhai", "भैया": "bhai", "bhaiya": "bhai", "यार": "yaar",
    "जी": "ji", "अब": "ab", "अभी": "abhi", "को": "ko",
    "मेरा": "mera", "ये": "ye", "यह": "ye",
}
_JOINED = {"kardo": "kar do", "krdo": "kar do", "करदो": "kar do"}

_FILLER = {"please", "bhai", "yaar", "ji", "now", "ab", "abhi"}
_YES = {"yes", "yeah", "yep", "haan"}

_DET = r"(?: (?:the|my|this|mera|ye))?"
_KAR = r"(?:kar (?:do|de|dena|dijiye)|karo|kariye)"
_EXPLICIT = re.compile("|".join((
    rf"(?:place|confirm){_DET} order",
    r"(?:place|confirm) it",
    rf"(?:(?:mera|ye) )?order(?: ko)?(?: (?:place|confirm))? {_KAR}",
    rf"(?:place|confirm) {_KAR}",
    rf"go ahead and (?:place|confirm){_DET} order",
    r"high value confirm(?:ed)?",
    r"confirm high value(?: order)?",
)))
_BARE = {"confirm", "confirmed", "go ahead", "proceed", "do it", "approve",
         "approved"}


def _tokens(message: str) -> list[str]:
    text = unicodedata.normalize("NFD", (message or "").lower())
    text = text.replace("\u093c", "").replace("\u0901", "\u0902")  # nukta, ँ
    text = unicodedata.normalize("NFC", text)
    tokens = []
    for raw in re.split(r"[\s.,!;:।॥…'\"\-]+", text):
        if raw:
            token = _VARIANTS.get(raw, raw)
            tokens.extend(_JOINED.get(token, token).split())
    return tokens


_VAGUE = {"ok", "okay", "k", "hmm", "hm", "sure", "haan", "accha", "acha",
          "theek", "thik", "hai", "fine", "हम्म", "ठीक", "है", "अच्छा", "ओके"}


def is_vague(message: str) -> bool:
    """A bare acknowledgement: not an approval, and not a new request."""
    tokens = [t for t in _tokens(message) if t not in _FILLER]
    return bool(tokens) and "?" not in message and all(t in _VAGUE for t in tokens)


def classify(message: str, input_mode: str = "text") -> str | None:
    if "?" in (message or ""):
        return None
    tokens = [t for t in _tokens(message) if t not in _FILLER]
    said_yes = False
    english_yes = False
    while tokens and tokens[0] in _YES | {"ok", "okay"}:
        said_yes = said_yes or tokens[0] in _YES
        english_yes = english_yes or tokens[0] in _YES - {"haan"}
        tokens = tokens[1:]
    core = " ".join(tokens)
    if _EXPLICIT.fullmatch(core):
        return "explicit"
    # speech can be background talk or an echo: the order must be named
    if input_mode == "voice":
        return None
    if core in _BARE or (not core and said_yes and english_yes):
        return "bare"
    return None
