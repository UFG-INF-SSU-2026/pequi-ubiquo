from dataclasses import dataclass


RATE = 16000
OVERLAP = RATE // 2
TAIL = 10400
FIRST_WINDOW = 2 * RATE
CADENCE = RATE
MAX_WINDOW = 20 * RATE


@dataclass(frozen=True)
class Word:
    start: int
    end: int
    text: str


def normalize(word):
    return "".join(char for char in word.casefold() if char.isalnum())


def advance(cursor, previous, words, end, *, previous_end=0, sealed=False):
    """Commit an agreed prefix and leave the latest hypothesis revisable."""
    if sealed:
        return words, (), end
    if previous == () and words == ():
        return (), (), max(cursor, previous_end - OVERLAP)
    count = 0
    for old, new in zip(previous or (), words):
        if (new.end > end - TAIL or normalize(old.text) != normalize(new.text)
                or abs(old.start - new.start) > OVERLAP or abs(old.end - new.end) > OVERLAP):
            break
        count += 1
    stable = words[:count]
    return stable, words[count:], max(word.end for word in stable) if stable else cursor
