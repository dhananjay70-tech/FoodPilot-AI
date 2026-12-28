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
    "कैंसिल": "cancel", "कैंसल": "cancel", "कैन्सल": "cancel",
    "रद्द": "cancel", "radd": "cancel",
    "नहीं": "nahi", "नही": "nahi", "nahin": "nahi", "मत": "mat",
    "रहने": "rehne", "rahne": "rehne",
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


_CANCEL_YES = re.compile("|".join((
    r"(?:cancel|confirm)(?: (?:the|my|this))?(?: (?:it|order|cancellation))?",
    rf"(?:(?:mera|ye) )?(?:order )?(?:ko )?cancel {_KAR}",
    r"go ahead|proceed|do it",
)))
_CANCEL_NO = re.compile("|".join((
    r"(?:no|nope|nahi|na)",
    r"(?:(?:no|nahi|na) )?(?:keep (?:it|(?:(?:my|the) )?order)"
    r"|(?:do not|don t) cancel(?: (?:it|(?:(?:my|the) )?order))?"
    r"|(?:order )?(?:cancel )?(?:mat (?:karo|karna|kariye)|rehne (?:do|de)))",
)))


def classify_cancel(message: str, input_mode: str = "text") -> str | None:
    """Reply to "shall I cancel this order?": 'yes', 'no' or None (neither)."""
    if "?" in (message or ""):
        return None
    tokens = [t for t in _tokens(message) if t not in _FILLER]
    if _CANCEL_NO.fullmatch(" ".join(tokens)):
        return "no"
    said_yes = False
    while tokens and tokens[0] in _YES | {"ok", "okay", "sure"}:
        said_yes = said_yes or tokens[0] in _YES
        tokens = tokens[1:]
    # speech can be background talk: the cancellation must be named
    if input_mode == "voice" and "cancel" not in tokens:
        return None
    core = " ".join(tokens)
    if _CANCEL_YES.fullmatch(core) or (not core and said_yes):
        return "yes"
    return None
