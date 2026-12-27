"""Which payment methods checkout offers.

Only Cash on Delivery exists: there is no payment gateway integration in this
project, so online methods cannot be switched on by configuration alone. Add
a method to _AVAILABLE only together with real gateway processing and
server-side payment verification.
"""

_METHODS = (
    ("upi", "UPI"),
    ("card", "Credit / Debit card"),
    ("netbanking", "Net banking"),
    ("cod", "Cash on Delivery"),
)
_AVAILABLE = frozenset({"cod"})

UNAVAILABLE_MESSAGE = (
    "Online payments are not currently available. Please choose Cash on "
    "Delivery."
)


def list_methods() -> list[dict]:
    return [{"id": i, "label": label, "available": i in _AVAILABLE}
            for i, label in _METHODS]


def is_available(method: str) -> bool:
    return method in _AVAILABLE
