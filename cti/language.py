"""Wording of the fixed phrases in the second language. No AI: a phrase without a translation stays in English."""
import yaml

from .content import CONTENT

LANGUAGES = ("en", "uk")


def load(lang, folder=CONTENT):
    """Return a function that translates one phrase."""
    words = {}
    for name in ("uk.yaml", "my_uk.yaml") if lang == "uk" else ():
        path = folder / name
        try:
            mine = (yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or {}
        except yaml.YAMLError as err:
            raise SystemExit(f"{name} is not valid YAML: {err}") from None
        if not isinstance(mine, dict) or not all(isinstance(x, str) for pair in mine.items() for x in pair):
            raise SystemExit(f"{name}: each line is an English phrase, a colon and its translation, both in quotes")
        words.update(mine)
    return lambda phrase: words.get(phrase, phrase)
