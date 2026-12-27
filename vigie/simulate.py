"""Trames de centrale fabriquées, pour essayer Vigie sans alarme."""
import itertools
from datetime import datetime, timedelta, timezone

from . import dc09, i18n

SOURCE = "Simulateur"
ZONES = {"intrusion": "p.door", "fin": "p.door", "sabotage": "p.siren", "panique": "p.button", "incendie": "p.kitchen",
         "fuite": "p.kitchen", "monoxyde": "p.kitchen"}
PAYLOADS = {
    "intrusion": "Nri1/BA1", "fin": "Nri1/BR1", "armement": "Nri1/CL1", "desarmement": "Nri1/OP1",
    "sabotage": "Nri1/TA2", "batterie": "Nri1/YT0", "test": "Nri1/RP0", "panique": "Nri1/PA3", "incendie": "Nri1/FA4",
    "fuite": "Nri1/WA5", "monoxyde": "Nri1/GA6", "panne": "Nri1/AT0",
}
ERRORS = ("crc", "horloge", "compte")
numbers = itertools.cycle(range(1, 10000))


def make(kind, account, key, lang="en"):
    def payload(k):
        return PAYLOADS[k] + ("^" + i18n.text(lang, ZONES[k]) if k in ZONES else "")
    now = datetime.now(timezone.utc)
    if kind in PAYLOADS:
        return dc09.build("SIA-DCS", next(numbers), account, payload(kind), key, now)
    if kind == "horloge":
        now += timedelta(hours=1)
    elif kind == "compte":
        account, key = "DEAD", None
    elif kind != "crc":
        raise ValueError(kind)
    raw = dc09.build("SIA-DCS", next(numbers), account, payload("intrusion"), key, now)
    if kind == "crc":
        raw = raw[:1] + (b"0000" if raw[1:5] != b"0000" else b"1111") + raw[5:]
    return raw
