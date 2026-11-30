import re
import unicodedata


WAKE_WORDS = {"tower", "tauer"}
PARTICLES = {"de", "da", "do", "das", "dos", "e"}
HANDOFF = re.compile(r"(?:passe|passa|passar|pode passar) a palavra (?:para|pra|a) (.+)")
FALLBACK = re.compile(r"(?:gostaria de passar|poderia passar|podemos passar|transfira|conceda) a palavra (?:para|pra|a) (.+)")
RETURN = re.compile(r"(?:devolva|devolve|devolver|retorne|retornar) a palavra (?:ao|para o|pro) coordenador")
RELEASE = re.compile(r"(?:encerre|encerrar|finalize|finalizar|termine|terminar) (?:a )?minha fala")
END = re.compile(r"(?:encerre|encerrar|finalize|finalizar|termine|terminar) a (?:reuniao|chamada)")
CONFLICT = re.compile(r"\b(?:e|depois|entao) (?:passe|passa|devolva|encerre|encerrar|finalize|finalizar|termine)\b")


def tokens(text):
    chars = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(char for char in chars if not unicodedata.combining(char))
    return re.findall(r"[^\W_]+", plain)


def activated(text):
    words = tokens(text)
    return bool(words and words[0] in WAKE_WORDS)


def classify(text, fallback=None):
    none = ("NONE", "")
    words = tokens(text)
    if (not words or words[0] not in WAKE_WORDS or len(words) > 40
            or any(word in WAKE_WORDS or word in {"nao", "nunca", "nem"} for word in words[1:])
            or any(quote in text for quote in ('"', '“', '”', '‘', '’'))):
        return none
    command = " ".join(words[1:]).removeprefix("por favor ").removesuffix(" por favor")
    if CONFLICT.search(command):
        return none
    for pattern, action in ((RETURN, "RETURN_TO_COORDINATOR"), (RELEASE, "RELEASE_TURN"), (END, "END")):
        if pattern.fullmatch(command):
            return action, ""
    handoff = HANDOFF.fullmatch(command)
    if handoff:
        return "HANDOFF", handoff[1]
    candidate = FALLBACK.fullmatch(command)
    if candidate and fallback:
        action, name = fallback(command)
        if action == "HANDOFF" and tokens(name) == candidate[1].split():
            return action, candidate[1]
    return none


def _ordered_subset(query, registered):
    remaining = iter(registered)
    return all(word in remaining for word in query)


def resolve(mention, profiles):
    words = tokens(mention)
    matches = []
    for device, given, family in profiles:
        first, last = tokens(given), tokens(family)
        for split in range(min(len(words), len(first)), 0, -1):
            asked_given, asked_family = words[:split], words[split:]
            if _ordered_subset(asked_given, first) and _ordered_subset(asked_family, last):
                reason = "GIVEN_NAME_REQUIRED" if asked_given != first else (
                    "UNIQUE" if any(word not in PARTICLES for word in asked_family) else "SURNAME_REQUIRED"
                )
                matches.append((device, reason))
                break
    if not matches:
        return "NOT_FOUND", []
    if len(matches) > 1:
        return "AMBIGUOUS", [device for device, _ in matches]
    return matches[0][1], [matches[0][0]]
