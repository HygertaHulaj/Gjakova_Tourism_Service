"""Text handling for the knowledge index: folding, tokens, word-form matching and chunking. Pure functions.

Albanian has no PostgreSQL text-search dictionary, and its nouns change endings (muze, muzeu, muzeun, muzeut).
Instead of a stemmer, two words match when one starts with the other and they differ by at most three letters
(at least four letters long). That covers most definite and case forms in both languages
("muze/muzeun", "xhami/xhamine", "museum/museums", "open/opening") with no dictionary to maintain.
"""

from __future__ import annotations

import re
import unicodedata

_FOLD = str.maketrans({"ë": "e", "ç": "c", "Ë": "e", "Ç": "c"})
_TOKEN = re.compile(r"[a-z0-9]+")


def _words(text: str) -> tuple[str, ...]:
    return tuple(text.split())


STOPWORDS = frozenset(
    _words(
        # English
        "a an and are as at be by can could do does did for from has have how i in is it its me my of on or our "
        "s so that the their them there these this to was we what when where which who why will with would you "
        "your about any some tell please get go "
        # Albanian (folded)
        "apo ai ajo ata ato dhe e eshte ishte jane jam je ka kam kane ke kjo ku kur ky mund ne nese nga nje "
        "o ose pa per qe sa se si te tek u une ju juve na mua cfare cili cila cilat cilet keto ketu atje nuk po "
        "duhet dua desha mire faleminderit pershendetje"
    )
)

# Words describing *what kind* of information is wanted. Matched against each chunk kind's own keywords
# (KIND_KEYWORDS), never against place content, so "how much" alone cannot make a place look relevant.
KIND_KEYWORDS: dict[str, tuple[str, ...]] = {
    "visit": _words(
        # hours
        "when open opening opens hours hour closed close closes time times today schedule visit visiting kur "
        "orar orari oraret hapur hapet hapen mbyllur mbyllet ora ore sot "
        # price
        "price prices cost costs ticket tickets fee fees free entry entrance admission euro eur pay "
        "cmim cmimi cmimet kushton kushtojne bileta bilete hyrja hyrje falas pagese paguaj "
        # address
        "address located location where directions street find ku "
        "adresa adrese ndodhet gjendet rruga vendndodhja "
        # accessibility
        "wheelchair accessible accessibility disabled ramp access "
        "karroce karrige rrota qasje qasshme aftesi "
        # contact
        "phone telephone call email contact website "
        "telefon telefoni numer kontakt uebfaqe"
    ),
    "history": _words(
        "history historic historical built century founded old year years story "
        "histori historia historik ndertuar ndertua shekull shekulli themeluar vjeter viti vite"
    ),
    "overview": (),
    "document": (),
}


def fold(text: str) -> str:
    """Lowercase, Albanian ë/ç folded, other accents removed (people often type without them)."""
    text = text.translate(_FOLD).lower()
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def tokens(text: str, *, keep_stopwords: bool = False) -> list[str]:
    found = _TOKEN.findall(fold(text))
    return found if keep_stopwords else [t for t in found if t not in STOPWORDS]


def forms_match(a: str, b: str) -> bool:
    """Same word in another form (see module docstring)."""
    if a == b:
        return True
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    return len(short) >= 4 and long_.startswith(short) and len(long_) - len(short) <= 3


# --- chunking ----------------------------------------------------------------------------------------------------

TARGET_CHARS = 900
MAX_CHARS = 1400
_HEADING = re.compile(r"^#{1,6}\s+(.*)$")


def split_paragraphs(text: str, target: int = TARGET_CHARS) -> list[str]:
    """Paragraphs merged up to about `target` characters; a long paragraph is split at sentence ends."""
    pieces: list[str] = []
    for paragraph in re.split(r"\n\s*\n", text.strip()):
        paragraph = " ".join(paragraph.split())
        if not paragraph:
            continue
        if len(paragraph) <= MAX_CHARS:
            pieces.append(paragraph)
            continue
        sentence_group = ""
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
            if sentence_group and len(sentence_group) + len(sentence) + 1 > target:
                pieces.append(sentence_group)
                sentence_group = ""
            sentence_group = f"{sentence_group} {sentence}".strip()
            while len(sentence_group) > MAX_CHARS:  # a single huge "sentence": hard split
                pieces.append(sentence_group[:target])
                sentence_group = sentence_group[target:]
        if sentence_group:
            pieces.append(sentence_group)

    merged: list[str] = []
    for piece in pieces:
        if merged and len(merged[-1]) + len(piece) + 2 <= target:
            merged[-1] = f"{merged[-1]}\n\n{piece}"
        else:
            merged.append(piece)
    return merged


def split_document(body: str) -> list[tuple[str | None, str]]:
    """Markdown-style document → (section heading, text) chunks. Headings start a new section."""
    sections: list[tuple[str | None, list[str]]] = [(None, [])]
    for line in body.splitlines():
        match = _HEADING.match(line.strip())
        if match:
            sections.append((match.group(1).strip(), []))
        else:
            sections[-1][1].append(line)
    chunks: list[tuple[str | None, str]] = []
    for heading, lines in sections:
        for piece in split_paragraphs("\n".join(lines)):
            chunks.append((heading, piece))
    return chunks
