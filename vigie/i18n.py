"""Textes traduits, un fichier JSON par langue dans static/i18n. Le journal ne garde que des codes."""
import json
import os

FOLDER = os.path.join(os.path.dirname(__file__), "static", "i18n")
TEXTS = {}
for _name in sorted(os.listdir(FOLDER)):
    if _name.endswith(".json"):
        with open(os.path.join(FOLDER, _name), encoding="utf-8") as _f:
            TEXTS[_name[:-5]] = json.load(_f)


def text(lang, key, *args, default=None):
    value = TEXTS.get(lang, TEXTS["en"]).get(key) or TEXTS["en"].get(key)
    if value is None:
        return key if default is None else default
    for i, arg in enumerate(args):
        value = value.replace("{%d}" % i, str(arg))
    return value


def label(lang, row):
    if row["kind"] != "acces":
        return text(lang, "k." + row["kind"])
    args = [text(lang, "m." + a) for a in row.get("args") or []]
    return text(lang, "a." + row["label"], *args, default=row["label"])


def reason(lang, row):
    return text(lang, "w." + row["reason"], *(row.get("args") or []), default=row["reason"]) if row["reason"] else ""


def gaps(lang, row):
    return " | ".join(text(lang, "g." + rule, *detail) if isinstance(detail, list) else detail
                      for rule, good, detail in row.get("checks") or [] if not good)
