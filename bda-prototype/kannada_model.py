"""Local OCR suggestion ranker. Never changes evidence or verified fields."""
from difflib import SequenceMatcher
from functools import lru_cache
import json
import math
from pathlib import Path
import re
import unicodedata

MODEL = Path(__file__).with_name("kannada_ranker.json")
TOKEN = re.compile(r"[\u0c80-\u0ce3\u0ce6-\u0cef\u200c\u200d]+")
JOINERS = str.maketrans("", "", "\u200c\u200d")


def clean(text):
    return unicodedata.normalize("NFC", text.translate(JOINERS))


def features(source, target):
    folded = source.replace("೦", "ಂ")
    similarity = SequenceMatcher(None, folded, target, autojunk=False).ratio()
    return [1, similarity, float(folded == target), abs(len(source)-len(target)),
            float(folded[0] == target[0]), float(folded[-1] == target[-1]),
            float("೦" in source), min(len(target), 15)/15]


def probability(weights, inputs):
    return 1 / (1 + math.exp(-sum(w*x for w, x in zip(weights, inputs))))


@lru_cache(maxsize=1)
def model():
    return json.loads(MODEL.read_text(encoding="utf8"))


@lru_cache(maxsize=1024)
def best(source):
    config = model()
    lexicon = config["terms"]
    if source in lexicon or len(source) < 5 or len(source) > 40 or re.search("[೧-೯]|^೦|೦$|೦೦", source):
        return None
    options = []
    for target in lexicon:
        if abs(len(source)-len(target)) > 1:
            continue
        inputs = features(source, target)
        if inputs[1] >= .83:
            options.append((probability(config["weights"], inputs), target))
    options.sort(reverse=True)
    if options and options[0][0] >= config["threshold"] and (len(options)==1 or options[0][0]-options[1][0]>.15):
        return options[0][1]


def suggest(text):
    suggestions = []
    for word in dict.fromkeys(TOKEN.findall(text)):
        term = best(clean(word))
        if term:
            suggestions.append({"observed": word, "suggested": term})
        if len(suggestions) == 40:
            break
    return suggestions


def preview(text, suggestions):
    mapping = {item["observed"]: item["suggested"] for item in suggestions}
    return TOKEN.sub(lambda m: mapping.get(m.group(), m.group()), text)
