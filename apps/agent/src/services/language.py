"""Fixed messages in the customer's own language.

Used only where no model writes the reply: handing over to staff, declining,
and saying that we do not know.
"""
import re
from typing import Dict, Optional, Sequence

_ROMAN_URDU = re.compile(
    r"\b(hai|hain|hy|ho|hoga|hogi|kya|kia|kiya|kab|kahan|kaise|kaisay|kitna|kitne|kitni|kitnay|mujhe|mujhay|mera|meri|mere|aap|ap|"
    r"apka|apki|apke|nahi|nahin|nai|chahiye|chahye|chaiye|karna|karni|karo|kar|raha|rahi|rahe|wala|wali|salam|assalam|shukriya|"
    r"bhai|se|ka|ki|ke|ko|mein|main|tha|thi|abhi|jaldi|paisay|paise|bhej|batao|bata|dein|den|"
    r"aur|agar|koi|kuch|yeh|ye|woh|wo|liye|lye|kal|aaj|aj|din|wapis|wapsi|dobara|chota|bara|jayega|jaye|jata|jati|jate|"
    r"karta|karti|karte|hota|hoti|hote|sakta|sakti|sakte|gaya|gayi|gaye|aya|aaya|mila|milega|bhi|sirf|bohat|bahut|ji|haan|naam)\b",
    re.IGNORECASE,
)
# Without "to" and "please", which Roman Urdu uses too.
_ENGLISH = re.compile(
    r"\b(the|is|are|was|do|does|did|what|when|where|how|can|could|would|i|my|you|your|want|need|have|for|and|of|any|this|that|it|we|many|much|there|which|who)\b",
    re.IGNORECASE,
)
_URDU_SCRIPT = re.compile(r"[\u0600-\u06FF]")

MESSAGES = {
    "handoff": {
        "english": "I have passed your conversation to our human support team. A team member will reply to you here.",
        "roman_urdu": "Main ne aap ki baat hamari team tak pohncha di hai. Team ka aik member yahin aap ko jawab dega.",
        "urdu": "میں نے آپ کی بات ہماری ٹیم تک پہنچا دی ہے۔ ٹیم کا ایک رکن یہیں آپ کو جواب دے گا۔",
    },
    "handoff_closed": {
        "english": "I have passed your conversation to our human support team. We are closed right now; a team member will reply here when we open.",
        "roman_urdu": "Main ne aap ki baat hamari team tak pohncha di hai. Abhi hum band hain, khulne par team ka aik member yahin jawab dega.",
        "urdu": "میں نے آپ کی بات ہماری ٹیم تک پہنچا دی ہے۔ ابھی ہم بند ہیں، کھلنے پر ٹیم کا ایک رکن یہیں جواب دے گا۔",
    },
    "no_evidence": {
        "english": "I don't have verified information on that. Would you like me to connect you with a team member?",
        "roman_urdu": "Is baare mein mere paas tasdeeq shuda maloomat nahi hain. Kya main aap ki baat team ke kisi member se karwa doon?",
        "urdu": "اس بارے میں میرے پاس تصدیق شدہ معلومات نہیں ہیں۔ کیا میں آپ کی بات ٹیم کے کسی رکن سے کروا دوں؟",
    },
    "declined": {
        "english": "I can't discuss that here, but I am happy to help with our products and services.",
        "roman_urdu": "Main is baare mein yahan baat nahi kar sakta, lekin hamari products aur services mein zaroor madad karunga.",
        "urdu": "میں اس بارے میں یہاں بات نہیں کر سکتا، لیکن ہماری مصنوعات اور خدمات میں ضرور مدد کروں گا۔",
    },
}


# There are no words to tell the language from, so it is said in both.
VOICE_NOTE_HANDOFF = (
    "Sorry, I could not process your voice note. I have passed it to our human support team, who will reply to you here. You can also type your message.\n\n"
    "Maazrat, aap ka voice note samajh nahi aaya. Hamari team ka aik member yahin aap ko jawab dega. Aap apna message likh kar bhi bhej sakte hain."
)
VOICE_NOTE_EMPTY = (
    "Sorry, I could not hear anything in your voice note. Please send it again or type your message.\n\n"
    "Maazrat, aap ke voice note mein awaz nahi aayi. Dobara bhej dein ya apna message likh dein."
)


def detect(text: Optional[str]) -> str:
    """'urdu', 'roman_urdu' or 'english'; ties go to English."""
    text = text or ""
    if _URDU_SCRIPT.search(text):
        return "urdu"
    return "roman_urdu" if len(_ROMAN_URDU.findall(text)) > len(_ENGLISH.findall(text)) else "english"


def of_customer(text: Optional[str], history: Sequence[Dict[str, str]] = ()) -> Optional[str]:
    """The language of the customer's latest words that show one.

    A name or an address does not, so then their earlier messages decide.
    """
    earlier = [turn["content"] for turn in reversed(history) if turn["role"] == "user"]
    for words in (text or "", *earlier):
        if any(pattern.search(words) for pattern in (_URDU_SCRIPT, _ROMAN_URDU, _ENGLISH)):
            return detect(words)
    return None


_NAMES = {"english": "English", "roman_urdu": "Roman Urdu (Urdu in Latin letters)", "urdu": "Urdu, in Urdu script (never Hindi letters)"}


def instruction(language: Optional[str]) -> str:
    """Goes last in the prompt: a model does not always notice the language by itself."""
    return f"\n\nThe customer writes {_NAMES[language]}. Write your whole reply in {_NAMES[language]}." if language else ""


def message(key: str, customer_text: Optional[str]) -> str:
    return MESSAGES[key][detect(customer_text)]
