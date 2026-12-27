"""Codec SIA DC-09 : lecture, vérification et construction des trames.

Trame : LF CRC(4 hex) 0LLL "ID" séquence [Rrcvr] Lpref [#compte] [données] [x...] _horodatage CR
Le CRC et la longueur portent sur les octets du premier guillemet jusqu'avant le CR.
"""
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

LF, CR = b"\n", b"\r"
MAX_FRAME = 1 + 4 + 4 + 0xFFF + 1
SUPPORTED = ("SIA-DCS", "ADM-CID", "NULL")
TS_FORMAT = "%H:%M:%S,%m-%d-%Y"

HEADER = re.compile(
    r'^"(?P<enc>\*?)(?P<id>[A-Z0-9-]{1,20})"(?P<seq>\d{4})'
    r"(?:R(?P<rcvr>[0-9A-Fa-f]{1,6}))?L(?P<line>[0-9A-Fa-f]{1,6})"
    r"(?:#(?P<acct>[0-9A-Fa-f]{3,16}))?\[(?P<rest>.*)$", re.S)
BODY = re.compile(
    r"^(?P<data>[^\[\]]*)\](?P<ext>(?:\[[^\[\]]*\])*)"
    r"(?:_(?P<ts>\d\d:\d\d:\d\d,\d\d-\d\d-\d{4}))?$", re.S)
SIA_EVENT = re.compile(r"(?:^N|/)(?P<mods>(?:[a-z]{2}[^/]*/)*)(?P<code>[A-Z]{2})(?P<zone>[0-9A-Fa-f]*)(?:\^(?P<text>[^^]*)\^?)?")
CID_EVENT = re.compile(r"^(?P<q>[136])(?P<code>[0-9A-F]{3}) (?P<group>[0-9A-F]{2}) (?P<zone>[0-9A-F]{3})$")


class FrameError(Exception):
    """Trame à jeter sans réponse (CRC, longueur, structure, déchiffrement)."""

    def __init__(self, reason, *args):
        super().__init__(reason)
        self.reason, self.details = reason, list(args)


class NotUnderstood(Exception):
    """Trame intacte mais non exploitable : réponse DUH."""

    def __init__(self, reason, message):
        super().__init__(reason)
        self.reason = reason
        self.message = message


@dataclass
class Event:
    code: str
    zone: str = ""
    text: str = ""
    qualifier: str = ""
    group: str = ""


@dataclass
class Message:
    token: str
    seq: str
    receiver: Optional[str]
    line: str
    account: str
    encrypted: bool = False
    data: str = ""
    extended: List[str] = field(default_factory=list)
    timestamp: Optional[datetime] = None
    events: List[Event] = field(default_factory=list)
    bar: bool = True  # la barre verticale sépare bien le bourrage des données


def _crc_step(crc):
    for _ in range(8):
        crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


CRC_TABLE = [_crc_step(i) for i in range(256)]


def crc16(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc = (crc >> 8) ^ CRC_TABLE[(crc ^ byte) & 255]
    return crc


def frame(body: bytes) -> bytes:
    if len(body) > 0xFFF:
        raise ValueError("frame too long")
    return LF + b"%04X%04X" % (crc16(body), len(body)) + body + CR


def unframe(raw: bytes) -> bytes:
    if not (raw.startswith(LF) and raw.endswith(CR)) or len(raw) < 11:
        raise FrameError("structure")
    head, body = raw[1:9], raw[9:-1]
    if not re.fullmatch(rb"[0-9A-Fa-f]{4}0[0-9A-Fa-f]{3}", head):
        raise FrameError("structure")
    if int(head[4:], 16) != len(body):
        raise FrameError("longueur", int(head[4:], 16), len(body))
    if int(head[:4], 16) != crc16(body):
        raise FrameError("crc", head[:4].decode(), "%04X" % crc16(body))
    return body


def parse_key(text: Optional[str]) -> Optional[bytes]:
    if not text:
        return None
    key = bytes.fromhex(text)
    if len(key) not in (16, 24, 32):
        raise ValueError("the AES key must have 32, 48 or 64 hexadecimal digits")
    return key


def _cipher(key):
    # Vecteur nul imposé par la norme ; le bourrage aléatoire en tête varie les messages.
    return Cipher(algorithms.AES(key), modes.CBC(bytes(16)))


def _encrypt(region: bytes, key: bytes) -> bytes:
    size = 16 - (len(region) + 1) % 16
    pad = bytearray()
    while len(pad) < size:
        byte = secrets.randbelow(256)
        if byte not in b"|[]\r\n":
            pad.append(byte)
    enc = _cipher(key).encryptor()
    return (enc.update(bytes(pad) + b"|" + region) + enc.finalize()).hex().upper().encode()


def _decrypt(hexa: str, key: bytes):
    """Rend (contenu, barre présente)."""
    if not hexa or len(hexa) % 32 or not re.fullmatch(r"[0-9A-Fa-f]+", hexa):
        raise FrameError("bloc")
    dec = _cipher(key).decryptor()
    plain = dec.update(bytes.fromhex(hexa)) + dec.finalize()
    if b"|" in plain:
        return plain.split(b"|", 1)[1], True
    # Certaines centrales oublient la barre dans un test de liaison : l'horodatage final prouve la bonne clé.
    tail = re.search(rb"\](?:\[[^\[\]]*\])*_\d\d:\d\d:\d\d,\d\d-\d\d-\d{4}$", plain)
    if not tail:
        raise FrameError("cle")
    return tail.group(), False


def _text(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def stamp(when: Optional[datetime] = None) -> bytes:
    return b"_" + (when or datetime.now(timezone.utc)).strftime(TS_FORMAT).encode()


def _events(token: str, payload: str) -> List[Event]:
    if token == "ADM-CID":
        m = CID_EVENT.match(payload)
        return [Event(m["code"], m["zone"], "", m["q"], m["group"])] if m else []
    if token == "SIA-DCS":
        return [Event(m["code"], m["zone"], (m["text"] or "").strip()) for m in SIA_EVENT.finditer(payload)]
    return []


def parse(raw: bytes, key_for=lambda account: None) -> Message:
    """Décode une trame complète. key_for(compte) rend la clé AES ou None."""
    head = HEADER.match(_text(unframe(raw)))
    if not head:
        raise FrameError("structure")
    msg = Message(head["id"], head["seq"], head["rcvr"], head["line"], (head["acct"] or "").upper(), bool(head["enc"]))
    if msg.token not in SUPPORTED:
        raise NotUnderstood("format", msg)
    rest = head["rest"]
    if msg.encrypted:
        key = key_for(msg.account)
        if key is None:
            raise FrameError("sans_cle")
        plain, msg.bar = _decrypt(rest, key)
        rest = _text(plain)
    body = BODY.match(rest)
    if not body:
        raise FrameError("cle" if msg.encrypted else "structure")
    msg.data = body["data"]
    msg.extended = re.findall(r"\[([^\[\]]*)\]", body["ext"])
    if body["ts"]:
        try:
            msg.timestamp = datetime.strptime(body["ts"], TS_FORMAT).replace(tzinfo=timezone.utc)
        except ValueError:
            raise NotUnderstood("horodatage", msg)
    if msg.encrypted and msg.timestamp is None:
        raise NotUnderstood("horodatage", msg)
    if msg.token == "NULL":
        return msg
    inner, sep, payload = msg.data.partition("|")
    if not sep or (inner and inner.lstrip("#").upper() != msg.account):
        raise NotUnderstood("compte", msg)
    msg.events = _events(msg.token, payload)
    if not msg.events:
        raise NotUnderstood("evenement", msg)
    return msg


def in_window(msg: Message, now: datetime, past: int = 40, future: int = 20) -> bool:
    return msg.timestamp is None or -past <= (msg.timestamp - now).total_seconds() <= future


def _address(msg: Message) -> bytes:
    return (("R" + msg.receiver if msg.receiver else "") + "L" + msg.line
            + ("#" + msg.account if msg.account else "")).encode()


def ack(msg: Message, key: Optional[bytes] = None, now=None) -> bytes:
    tail = msg.seq.encode() + _address(msg) + b"["
    if msg.encrypted:
        return frame(b'"*ACK"' + tail + _encrypt(b"]" + stamp(now), key))
    # Une trame horodatée reçoit un acquittement horodaté.
    return frame(b'"ACK"' + tail + b"]" + (stamp(now) if msg.timestamp else b""))


def duh(msg: Message) -> bytes:
    return frame(b'"DUH"' + msg.seq.encode() + _address(msg) + b"[]")


def nak(now=None) -> bytes:
    return frame(b'"NAK"0000R0L0A0[]' + stamp(now))


def build(token, seq, account, payload="", key=None, now=None, line="0") -> bytes:
    """Construit une trame de centrale (simulateur et tests)."""
    region = (("#%s|%s" % (account, payload)) if token != "NULL" else "").encode() + b"]" + stamp(now)
    head = '"%s%s"%04dL%s#%s[' % ("*" if key else "", token, seq, line, account)
    return frame(head.encode() + (_encrypt(region, key) if key else region))
