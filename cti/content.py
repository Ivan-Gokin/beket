"""The only door between the engine and the content.

The engine is this folder and site/. It holds no names, countries, word lists or texts. All of that is in the content folder:
content/ next to the engine, or wherever CTI_CONTENT points. Everything collected is in a third place, the data (store.py)."""
import os
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ENGINE = Path(__file__).resolve().parent.parent
CONTENT = Path(os.environ.get("CTI_CONTENT") or ENGINE / "content").resolve()


def read(name, folder=CONTENT, kind=dict):
    path = folder / name
    try:
        data = yaml.safe_load(path.read_text("utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"{path} is missing") from None
    except yaml.YAMLError as err:
        raise SystemExit(f"{name} is not valid YAML: {err}") from None
    if not isinstance(data, kind):
        raise SystemExit(f"{name} is empty or has the wrong form")
    return data


def pattern(text, where, flags=0):
    try:
        return re.compile(text, flags)
    except re.error as err:
        raise SystemExit(f"{where} is not a valid regular expression: {err}") from None


class Place:
    """The country that the reports are read for, and the national team that numbers clusters. From place.yaml."""
    def __init__(self, folder=CONTENT):
        data = read("place.yaml", folder)
        country, team = data.get("country") or {}, data.get("team") or {}
        needed = {"name", "language", "hosts", "list", "article", "page", "folder", "report", "report_name", "cluster", "about"}
        if not {"code", "name", "adjective"} <= set(country) or not needed <= set(team):
            raise SystemExit(f"place.yaml: country needs code, name and adjective; team needs {', '.join(sorted(needed))}")
        self.code, self.country, self.adjective = country["code"], country["name"], country["adjective"]
        self.team, self.language, self.hosts, self.folder, self.about = team["name"], team["language"], team["hosts"], team["folder"], team["about"]
        self.list, self.article, self.page, self.report_name = team["list"], team["article"], team["page"], team["report_name"]
        try:
            self.zone = ZoneInfo(country.get("zone", "UTC"))
        except (KeyError, ValueError, OSError, TypeError):
            raise SystemExit("place.yaml: zone must be a time zone, such as Europe/Paris") from None
        self.old_columns = team.get("old_columns") or {}
        self.report = pattern(team["report"], "place.yaml, team: report")                      # its first group is the number
        self.number = pattern(rf"(?:{team['cluster']})\b", "place.yaml, team: cluster")         # a cluster's number, such as ABC-0001
        self.numbers = pattern(rf"\b(?:{team['cluster']})\b", "place.yaml, team: cluster")


class Words:
    """The words looked for in reports. From rules.yaml."""
    def __init__(self, folder=CONTENT):
        self.data = read("rules.yaml", folder)

    def __call__(self, name, flags=re.I):
        words = self.data.get(name)
        if not isinstance(words, list) or not words or not all(isinstance(w, str) and w for w in words):
            raise SystemExit(f"rules.yaml: {name} must be a list of words or patterns")
        return pattern("|".join(words), f"rules.yaml, {name}", flags)

    def plain(self, name):
        if not isinstance(self.data.get(name), list):
            raise SystemExit(f"rules.yaml: {name} must be a list")
        return self.data[name]


PLACE, WORDS = Place(), Words()
