import os
import re
import unittest

from vigie import codes, conform, dc09, i18n, protect, simulate
from vigie.server import MODES

ROOT = os.path.join(os.path.dirname(i18n.__file__))


def read(*name):
    with open(os.path.join(ROOT, *name), encoding="utf-8") as f:
        return f.read()


class Languages(unittest.TestCase):
    def test_same_keys_and_values_everywhere(self):
        def shape(texts):
            return {k: sorted(set(re.findall(r"\{\d\}", v))) for k, v in texts.items()}
        for lang, texts in i18n.TEXTS.items():
            self.assertEqual(shape(texts), shape(i18n.TEXTS["en"]), lang)
            self.assertTrue(all(v.strip() for v in texts.values()), lang)
        self.assertEqual(set(re.findall(r"(\w+): '", re.search(r"const LANGS = \{(.*)\}", read("static", "app.js"))[1])), set(i18n.TEXTS))

    def test_every_code_has_a_text(self):
        server, web, frames = read("server.py"), read("web.py"), read("dc09.py")
        used = {"k." + k for k in {*codes.KINDS, *protect.KINDS, *protect.EXACT.values(), *(k for k, _ in protect.PARTS), *codes.ALARMS, *codes.SIA.values(), "liaison", "autre", "illisible"}}
        used |= {p + r[0] for r in conform.RULES for p in ("r.", "g.")} | {p + m for m in MODES for p in ("m.", "h.")}
        used |= {"e." + c for c in re.findall(r'fail\(\d+, "(\w+)"', web)} | set(simulate.ZONES.values())
        used |= {"w." + c for c in re.findall(r'(?:FrameError|NotUnderstood)\("(\w+)"', frames) + re.findall(r'"(?:ignoree|nak|duh|ack)", \["(\w+)"', server)}
        used |= {"a." + c for c in re.findall(r'_log\(request, "(\w+)"', web)}
        used |= set(re.findall(r"\bt\('([^']+[^.'])'", read("static", "app.js")))
        used |= set(re.findall(r'data-t(?:-\w+)?="([^"]+)"', read("static", "index.html")))
        self.assertEqual(used - set(i18n.TEXTS["en"]), set())

    def test_manual_in_every_language(self):
        def lines(lang):
            return read("static", "manual", lang + ".txt").strip().split("\n")
        def shape(rows):
            return [(re.match(r"# |1\. |= |> |", r)[0], sorted(re.findall(r"\{\d\}|\[\[.+?\]\]", r)), r.count(" | ") if r[:2] == "= " else 0) for r in rows]
        chapters = re.search(r"const CHAPTERS = \[(.*)\]", read("static", "app.js"))[1].count(",") + 1
        for lang in i18n.TEXTS:
            rows = lines(lang)
            self.assertEqual(shape(rows), shape(lines("en")), lang)
            self.assertEqual(sum(r[:2] == "# " for r in rows), chapters)
            self.assertEqual(set(re.findall(r"\[\[(.+?)\]\]", " ".join(rows))) - set(i18n.TEXTS[lang]), set())
            # La trame donnée en exemple est une vraie trame valide.
            example = next(r[2:] for r in rows if "SIA-DCS" in r and r[:2] == "> ")
            self.assertEqual(dc09.parse(b"\n" + example.encode() + b"\r").events[0].code, "BA")
            self.assertEqual([r[2:6] for r in rows if re.match(r"= [0-9A-F]{4} \|", r)][:2], [example[:4], example[4:8]])

    def test_row_texts(self):
        row = {"kind": "acces", "label": "mode", "args": ["nak"], "reason": "", "checks": [["heure", False, [3600]], ["crc", True, []]]}
        self.assertEqual(i18n.label("fr", row), "Mode de réponse : Refus")
        self.assertIn("3600", i18n.gaps("de", row))
        self.assertEqual(i18n.label("xx", {"kind": "test"}), "Periodic test")
        self.assertEqual(i18n.label("fr", {"kind": "acces", "label": "Ancien texte"}), "Ancien texte")
