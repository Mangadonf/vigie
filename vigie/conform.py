"""Compare chaque trame reçue au texte de la norme SIA DC-09.

Les règles marquées « lu » s'appuient sur un passage lu de la norme (édition 2021, lue en partie).
Les autres viennent de la bibliothèque open source publiée par la SIA : github.com/Swissdotnet/sia-dc-09-library.
"""
import re
import time
from collections import OrderedDict

from . import dc09

RULES = [  # identifiant, section, lu ; énoncé dans i18n, clé r.<identifiant>
    ("debut", "5.5.1.1", True),
    ("crc", "5.5.1.2", True),
    ("longueur", "5.5.1.3", True),
    ("format", "5.5.1.4", True),
    ("sequence", "5.5.1.5", True),
    ("suite", "5.5.1.5", True),
    ("renvoi", "5.5.1.5", True),
    ("compte", "5.5.1.6.1", True),
    ("chiffre", "5.4.4, 5.4.7", True),
    ("barre", "5.4.4", True),
    ("contenu", "5.5.1.7", False),
    ("heure", "5.5.1.9", False),
]
HEAD = re.compile(rb'^"(\*?)([^"]*)"(.{4})[^#\[]*(?:#([^\[]*))?\[(.*)$', re.S)


class Conformity:
    def __init__(self):
        self.last = OrderedDict()  # (source, compte) -> dernier message

    def check(self, raw, msg, peer, reason="", late=None):
        """Rend (contrôles, renvoi). Un contrôle vaut [règle, respectée, valeurs à citer]."""
        found = []

        def note(rule, good, *detail):
            found.append([rule, bool(good), [] if good else [d[:40] if isinstance(d, str) else d for d in detail]])
        note("debut", raw[:1] == dc09.LF, raw[:1].hex())
        head = re.match(rb'^\n?([^"]*)(".*)\r$', raw, re.S)
        if not head:
            return found, None
        prefix, body = head.groups()
        size = prefix[4:]
        good = re.fullmatch(rb"0[0-9A-Fa-f]{3}", size) and int(size, 16) == len(body)
        note("longueur", good, size.decode("ascii", "backslashreplace"), "%04X" % len(body))
        crc = re.fullmatch(rb"[0-9A-Fa-f]{4}", prefix[:4]) and int(prefix[:4], 16) == dc09.crc16(body)
        note("crc", crc, prefix[:4].decode("ascii", "backslashreplace"), "%04X" % dc09.crc16(body))
        parts = HEAD.match(body)
        if not crc or not parts:  # trame abîmée : la suite ne prouverait rien
            return found, None
        star, token, seq, account, rest = parts.groups()
        if star and msg:
            note("barre", msg.bar)
        if token == b"NULL":  # numérotation des tests de liaison : règle non lue
            return found, None
        note("format", token in (b"SIA-DCS", b"ADM-CID"), token.decode("ascii", "backslashreplace"))
        note("sequence", re.fullmatch(rb"\d{4}", seq) and seq != b"0000", seq.decode("ascii", "backslashreplace"))
        note("compte", re.fullmatch(rb"[0-9A-Fa-f]{3,16}", account or b""), (account or b"-").decode("ascii", "backslashreplace"))
        if star:
            note("chiffre", re.fullmatch(rb"(?:[0-9A-Fa-f]{32})+", rest), len(rest))
        if not msg:
            return found, None
        note("contenu", reason not in ("compte", "evenement"))
        if late is not None:
            note("heure", not late, late)
        return found, self._order(found, note, msg, peer)

    def _order(self, found, note, msg, peer):
        if not msg.seq.isdigit() or msg.seq == "0000":
            return None
        key, now = (peer, msg.account), time.monotonic()
        before = self.last.get(key)
        entry = {"seq": msg.seq, "data": msg.data, "sent": msg.timestamp, "at": now, "times": 1}
        repeat = None
        if before and before["data"] == msg.data and before["seq"] == msg.seq:
            entry["times"] = before["times"] + 1
            repeat = {"times": entry["times"], "gap": round(now - before["at"], 1)}
            note("renvoi", True)
        elif before and before["data"] == msg.data and msg.timestamp and before["sent"] == msg.timestamp:
            note("renvoi", False, before["seq"], msg.seq)
        elif before:
            expected = "%04d" % (int(before["seq"]) % 9999 + 1)
            note("suite", msg.seq == expected, expected, msg.seq)
        self.last[key] = entry
        self.last.move_to_end(key)
        if len(self.last) > 1000:
            self.last.popitem(last=False)
        return repeat


def report(rows):
    """Bilan par règle, sur des lignes du journal."""
    table = {r[0]: {"rule": r[0], "section": r[1], "read": r[2], "good": 0, "bad": 0, "examples": []} for r in RULES}
    for row in rows:
        for rule, good, detail in row.get("checks") or []:
            line = table[rule]
            line["good" if good else "bad"] += 1
            if not good:
                line["examples"] = (line["examples"] + [{"id": row["id"], "at": row["at"], "detail": detail}])[-3:]
    repeats = [dict(r["repeat"], id=r["id"], at=r["at"], mode=r.get("mode")) for r in rows if r.get("repeat")]
    return {"rules": list(table.values()), "frames": len(rows), "repeats": repeats[-10:]}
