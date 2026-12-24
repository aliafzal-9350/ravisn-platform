"""Keeps customers' contact details away from outside AI providers.

Phone numbers, e-mail addresses and CNIC numbers become placeholders before a
prompt leaves our servers and are put back into the answer, so the model can
still say "we will call [PHONE_1]" or pass the number to a tool.
"""
import re
from typing import Any, Dict

_PATTERNS = (
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("CNIC", re.compile(r"(?<!\d)\d{5}-?\d{7}-?\d(?!\d)")),
    # Pakistani mobiles and landlines, and any number written with a country code.
    ("PHONE", re.compile(r"(?<![\d+])(?:(?:\+|00)?92[\s-]?|0)3\d{2}[\s-]?\d{3}[\s-]?\d{4}(?!\d)")),
    ("PHONE", re.compile(r"(?<![\d+])0\d{2,3}[\s-]?\d{7,8}(?!\d)")),
    ("PHONE", re.compile(r"\+\d[\d\s()-]{7,16}\d")),
)


class Redactor:
    """One per provider call; the same value always gets the same placeholder."""

    def __init__(self) -> None:
        self._placeholders: Dict[str, str] = {}

    def _placeholder(self, kind: str, value: str) -> str:
        if value not in self._placeholders:
            number = sum(p.startswith(f"[{kind}_") for p in self._placeholders.values()) + 1
            self._placeholders[value] = f"[{kind}_{number}]"
        return self._placeholders[value]

    def mask(self, value: Any) -> Any:
        """Mask text, also inside lists and dicts (chat messages)."""
        if isinstance(value, str):
            for kind, pattern in _PATTERNS:
                value = pattern.sub(lambda m, k=kind: self._placeholder(k, m.group()), value)
            return value
        if isinstance(value, list):
            return [self.mask(item) for item in value]
        if isinstance(value, dict):
            return {key: self.mask(item) for key, item in value.items()}
        return value

    def unmask(self, text: str) -> str:
        for value, placeholder in self._placeholders.items():
            text = text.replace(placeholder, value)
        return text
