from difflib import SequenceMatcher

from config import SIMILARITY_FLAG_PERCENT


def compare_texts(left, right):
    a = " ".join((left or "").split())
    b = " ".join((right or "").split())
    if len(a) < 40 or len(b) < 40:
        return {"similarity_percent": 0, "matching_excerpt": "", "flagged": 0}
    matcher = SequenceMatcher(None, a.lower(), b.lower())
    ratio = round(matcher.ratio() * 100, 1)
    block = matcher.find_longest_match(0, len(a), 0, len(b))
    excerpt = a[block.a:block.a + block.size].strip()
    if len(excerpt) < 24:
        excerpt = ""
    flagged = 1 if ratio >= SIMILARITY_FLAG_PERCENT and excerpt else 0
    return {
        "similarity_percent": ratio,
        "matching_excerpt": excerpt[:280],
        "flagged": flagged,
    }
