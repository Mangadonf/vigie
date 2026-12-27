"""Compte unique : mot de passe Argon2id, code TOTP, sessions en mémoire, limitation des essais."""
import asyncio
import base64
import hashlib
import hmac
import secrets
import struct
import time
from collections import OrderedDict

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

IDLE, ABSOLUTE = 2 * 3600, 12 * 3600
TRIES, WINDOW = 5, 900


def totp(secret, step):
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 15
    return "%06d" % ((struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1000000)


class Auth:
    def __init__(self, store, clock=time.time):
        self.store, self.clock = store, clock
        self.hasher = PasswordHasher()
        self.decoy = self.hasher.hash(secrets.token_hex(16))
        self.sessions, self.failures = {}, OrderedDict()
        self.gate = asyncio.Semaphore(2)  # Argon2 coûte 64 Mo par calcul
        self.setup_code = None if store.get("admin") else secrets.token_hex(8)
        self.pending = None

    def blocked(self, ip):
        now = self.clock()
        tries = [t for t in self.failures.get(ip, []) if t > now - WINDOW]
        return len(tries) >= TRIES and round(tries[-TRIES] + WINDOW - now) + 1

    def _fail(self, ip):
        tries = self.failures.pop(ip, [])[-TRIES + 1:]
        self.failures[ip] = tries + [self.clock()]
        while len(self.failures) > 5000:
            self.failures.popitem(last=False)

    def _step(self, secret, code, last=0):
        """Rend le pas de temps du code s'il est bon et jamais utilisé."""
        now = int(self.clock() // 30)
        found = None
        for step in (now - 1, now, now + 1):
            if hmac.compare_digest(totp(secret, step).encode(), str(code).encode()) and step > last:
                found = step
        return found

    def check_setup(self, ip, code):
        if self.setup_code and hmac.compare_digest(self.setup_code.encode(), str(code).strip().encode()):
            return True
        self._fail(ip)
        return False

    def begin(self):
        self.pending = self.pending or base64.b32encode(secrets.token_bytes(20)).decode()
        return self.pending

    async def finish(self, ip, password, code):
        step = self._step(self.pending, code) if self.pending else None
        if not step:
            self._fail(ip)
            return None
        async with self.gate:
            hashed = await asyncio.get_running_loop().run_in_executor(None, self.hasher.hash, password)
        if not self.setup_code:
            return None
        self.store.set("admin", {"password": hashed, "secret": self.pending, "step": step})
        self.setup_code = self.pending = None
        return self.open()

    async def login(self, ip, password, code):
        self._fail(ip)  # compté d'avance : des essais simultanés ne contournent pas la limite
        admin = self.store.get("admin")
        async with self.gate:
            good = await asyncio.get_running_loop().run_in_executor(
                None, self._verify, admin["password"] if admin else self.decoy, password)
        admin = self.store.get("admin")
        step = self._step(admin["secret"], code, admin["step"]) if admin else None
        if not (admin and good and step):
            return None
        self.store.set("admin", dict(admin, step=step))
        self.failures.pop(ip, None)
        return self.open()

    def _verify(self, hashed, password):
        try:
            return self.hasher.verify(hashed, password)
        except (VerificationError, InvalidHashError):
            return False

    @staticmethod
    def _key(token):
        return hashlib.sha256(token.encode()).digest()

    def open(self):
        token, now = secrets.token_urlsafe(32), self.clock()
        self.sessions = {k: v for k, v in self.sessions.items() if self._alive(v)}
        self.sessions[self._key(token)] = [now, now]
        return token

    def _alive(self, session):
        now = self.clock()
        return now - session[0] < ABSOLUTE and now - session[1] < IDLE

    def valid(self, token, touch=True):
        session = self.sessions.get(self._key(token)) if token else None
        if not session or not self._alive(session):
            return False
        if touch:
            session[1] = self.clock()
        return True

    def close(self, token):
        self.sessions.pop(self._key(token), None)
