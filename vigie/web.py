"""Interface web : API JSON, flux en direct et fichiers statiques."""
import asyncio
import csv
import io
import ipaddress
import json
import os
import secrets
import time

import segno
from aiohttp import web

from . import codes, conform, i18n, protect, simulate
from .server import MODES

STATIC = os.path.join(os.path.dirname(__file__), "static")
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/app.css": ("app.css", "text/css"), "/icon.svg": ("icon.svg", "image/svg+xml")}
FILES.update({"/i18n/%s.json" % lang: ("i18n/%s.json" % lang, "application/json") for lang in i18n.TEXTS})
FILES.update({"/manual/%s.txt" % lang: ("manual/%s.txt" % lang, "text/plain") for lang in i18n.TEXTS})
COOKIE = "__Host-vigie"
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                               "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "Strict-Transport-Security": "max-age=31536000", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer", "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin", "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cache-Control": "no-store", "Server": "Vigie",
}
PUBLIC = {"/api/session", "/api/login", "/api/setup", "/api/setup/finish", "/health"}
HOOK, MAX_HOOK = "/api/protect", 4 << 20  # une vignette jointe tient dans cette limite, sans être gardée
FILTERS = {"alarme", "autre", "refus"}
DC09 = "json_extract(record,'$.transport')<>'%s'" % protect.TRANSPORT


def fail(status, code, *args):
    """L'interface traduit le code, clé e.<code>."""
    return web.json_response({"error": code, "args": args}, status=status)


class Site:
    def __init__(self, config, receiver, auth):
        self.receiver, self.store, self.auth = receiver, receiver.store, auth
        self.hosts = {h.lower() for h in config.get("hosts", ["localhost", "127.0.0.1"])}
        self.proxies = [ipaddress.ip_network(n) for n in config.get("proxies", [])]
        self.streams = 0
        self.token = self.store.get("hook")
        if not self.token:
            self.token = secrets.token_urlsafe(32)
            self.store.set("hook", self.token)
        self.app = web.Application(middlewares=[self.guard], client_max_size=4096)
        for path in FILES:
            self.app.router.add_get(path, self.file)
        self.app.add_routes([
            web.get("/health", self.health), web.get("/api/session", self.session), web.post("/api/login", self.login),
            web.post("/api/setup", self.setup), web.post("/api/setup/finish", self.finish), web.post("/api/logout", self.logout),
            web.get("/api/state", self.state), web.get("/api/journal", self.journal), web.get("/api/export.csv", self.export),
            web.get("/api/conformity", self.conformity), web.get("/api/verify", self.verify), web.get("/api/key", self.key), web.get("/api/hook", self.hook_token), web.post(HOOK, self.hook), web.get("/api/stream", self.stream), web.post("/api/handled", self.handled),
            web.post("/api/mode", self.mode), web.post("/api/chrono", self.chrono),
            web.post("/api/simulate", self.simulate)])
        self.tasks = set()

    def client(self, request):
        peer = request.remote or "0.0.0.0"
        if any(ipaddress.ip_address(peer) in n for n in self.proxies):
            # Le mandataire ajoute l'adresse réelle à la fin ; le début peut être forgé par le client.
            last = request.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
            try:
                return str(ipaddress.ip_address(last))
            except ValueError:
                pass
        return peer

    @web.middleware
    async def guard(self, request, handler):
        try:
            response = await self._guard(request, handler)
        except web.HTTPException as e:
            response = fail(e.status, "request")
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
            response = fail(400, "request")
        if not response.prepared:
            response.headers.update(HEADERS)
        return response

    async def _guard(self, request, handler):
        host = request.host.lower()
        if host.rsplit(":", 1)[0] not in self.hosts:
            return fail(421, "host")
        if request.path == HOOK:  # Protect n'a ni session ni origine : son jeton le prouve
            return await handler(request)
        if request.method not in ("GET", "HEAD"):
            origin = request.headers.get("Origin", "")
            if origin.split("://")[-1].lower() != host or request.content_type != "application/json":
                return fail(403, "origin")
        if request.path not in PUBLIC and request.path not in FILES:
            # Le flux et l'actualisation automatique ne prolongent pas une session inactive.
            if not self.auth.valid(request.cookies.get(COOKIE), touch=request.headers.get("X-Auto") != "1"):
                return fail(401, "session")
        return await handler(request)

    async def file(self, request):
        name, kind = FILES[request.path]
        return web.FileResponse(os.path.join(STATIC, name), headers=dict(HEADERS, **{"Content-Type": kind + "; charset=utf-8"}))

    async def health(self, request):
        return web.json_response({"ok": True})

    async def session(self, request):
        return web.json_response({"connected": self.auth.valid(request.cookies.get(COOKIE), touch=False), "setup": self.auth.setup_code is not None})

    def _log(self, request, label, category="autre", verdict="info", args=()):
        self.receiver.publish(kind="acces", category=category, verdict=verdict, peer=self.client(request), transport="Web", label=label, args=list(args), reason="")

    def _welcome(self, token):
        response = web.json_response({"ok": True})
        response.set_cookie(COOKIE, token, path="/", secure=True, httponly=True, samesite="Strict")
        return response

    def _wait(self, ip):
        left = self.auth.blocked(ip)
        return fail(429, "wait", left // 60 + 1) if left else None

    async def login(self, request):
        ip, body = self.client(request), await request.json()
        blocked = self._wait(ip)
        if blocked:
            return blocked
        token = await self.auth.login(ip, str(body["password"])[:200], str(body["code"]).replace(" ", ""))
        if not token:
            self._log(request, "echec", "refus", "bloquee")
            return fail(401, "login")
        self._log(request, "connexion")
        return self._welcome(token)

    async def setup(self, request):
        ip, body = self.client(request), await request.json()
        blocked = self._wait(ip)
        if blocked:
            return blocked
        if not self.auth.check_setup(ip, body["setup"]):
            return fail(401, "setup")
        secret = self.auth.begin()
        qr = segno.make("otpauth://totp/Vigie?secret=%s&issuer=Vigie" % secret, error="m")
        return web.json_response({"secret": secret, "qr": qr.svg_data_uri(scale=5, border=2, light="#fff")})

    async def finish(self, request):
        ip, body = self.client(request), await request.json()
        blocked = self._wait(ip)
        if blocked:
            return blocked
        if not self.auth.check_setup(ip, body["setup"]):
            return fail(401, "setup")
        password = str(body["password"])
        if not 12 <= len(password) <= 200:
            return fail(400, "short")
        token = await self.auth.finish(ip, password, str(body["code"]).replace(" ", ""))
        if not token:
            return fail(401, "code")
        self._log(request, "cree")
        return self._welcome(token)

    async def logout(self, request):
        self.auth.close(request.cookies.get(COOKIE, ""))
        response = web.json_response({"ok": True})
        response.set_cookie(COOKIE, "", path="/", max_age=0, secure=True, httponly=True, samesite="Strict")
        return response

    def _alarm(self):
        """Dernière alarme acceptée, ni traitée ni suivie de sa fin."""
        found = self.store.rows("id > ? AND json_extract(record,'$.category')='alarme'", (self.store.get("handled", 0),), 1, True)
        if not found:
            return None
        row = found[0]
        zones = {e["zone"] for e in row["events"]}
        for later in self.store.rows("id > ? AND json_extract(record,'$.verdict')='ack'", (row["id"],)):
            if {"fin", "retablissement"} & set(later["kinds"]) and zones & {e["zone"] for e in later["events"]}:
                return None
        return row

    async def hook(self, request):
        given = request.headers.get("Authorization", "").partition(" ")
        if given[0].lower() != "bearer" or not secrets.compare_digest(given[2].strip().encode(), self.token.encode()):
            self.receiver.refuse(self.client(request), protect.TRANSPORT, "jeton")
            return fail(401, "token")
        body = bytearray()
        async for chunk in request.content.iter_chunked(65536):
            body += chunk
            if len(body) > MAX_HOOK:
                return fail(413, "request")
        return web.json_response({"ok": True}) if self.receiver.hook(bytes(body), self.client(request)) else fail(429, "busy")

    async def hook_token(self, request):
        return web.json_response({"token": self.token})

    def _counts(self, where):
        return dict(self.store.db.execute(
            "SELECT k.value, COUNT(*) FROM journal, json_each(journal.record,'$.kinds') k "
            "WHERE json_extract(record,'$.verdict')='ack' AND json_extract(record,'$.reason')='' "
            "AND json_extract(record,'$.peer')<>? AND " + where + " GROUP BY 1", (simulate.SOURCE,)))

    async def state(self, request):
        now = time.time()
        start = (int(now // 3600) - 23) * 3600
        hours = [dict(at=start + i * 3600, alarme=0, autre=0, refus=0) for i in range(24)]
        # Le graphique et les chiffres décrivent les trames, pas les connexions à l'interface.
        recent = [r for r in self.store.rows("at >= ?", (start,)) if r["kind"] != "acces" and r["transport"] != protect.TRANSPORT]
        for r in recent:
            hours[min(23, int((r["at"] - start) // 3600))][r["category"]] += 1
        times = sorted(r["ms"] for r in recent if r["verdict"] == "ack")
        counts, seen = self._counts(DC09), self._counts("NOT " + DC09)
        last = self.store.rows("json_extract(record,'$.verdict')='ack' AND " + DC09, (), 1, True)
        return web.json_response({
            "now": now, "alarm": self._alarm(), "last": last[0] if last else None, "hours": hours,
            "stats": {"total": len(recent), "alarme": sum(h["alarme"] for h in hours), "refus": sum(h["refus"] for h in hours),
                      "ms": times[len(times) // 2] if times else None},
            "signals": [{"kind": k, "count": counts.get(k, 0)} for k in codes.KINDS],
            "protect": [{"kind": k, "count": seen.get(k, 0), "alarm": k in codes.ALARMS} for k in protect.KINDS],
            "mode": self.receiver.mode, "mode_left": self.receiver.mode_left, "chrono": self.receiver.chrono,
            "chronos": self.store.chronos(), "port": self.receiver.port,
            "internet": {"port": self.receiver.opening.port, "address": self.receiver.opening.address} if self.receiver.opening else None,
            "security": {"open": self.receiver.open_to_all, "allow": [str(n) for n in self.receiver.allow],
                         "accounts": [{"id": a, "generated": a in self.receiver.generated, "key": len(k) * 8 if k else 0, "strict": s} for a, (k, s) in self.receiver.accounts.items()]}})

    async def key(self, request):
        key = self.receiver.generated.get(request.query.get("account", ""))
        return web.json_response({"key": key}) if key else fail(404, "unknown", 404)

    def _query(self, request):
        where, args = ["1"], []
        category, text = request.query.get("filter", ""), request.query.get("q", "").strip()[:80]
        if category in FILTERS:
            where.append("json_extract(record,'$.category')=?")
            args.append(category)
        if category == "protect":
            where.append("NOT " + DC09)
        if text:
            # Le journal garde des codes : l'interface envoie ceux dont le nom traduit contient le texte cherché.
            kinds = [k for k in request.query.get("kinds", "").split(",")[:40] if k]
            match = "".join(" OR json_extract(record,'$.label')=?" for _ in kinds)
            where.append("(record LIKE ? ESCAPE '\\'" + match + ")")
            quoted = json.dumps(text, ensure_ascii=False)[1:-1]
            args.append("%" + quoted.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
            args.extend(kinds)
        return where, args

    async def journal(self, request):
        where, args = self._query(request)
        if "before" in request.query:
            where.append("id < ?")
            args.append(int(request.query["before"]))
        rows = self.store.rows(" AND ".join(where), args, 51, True)
        return web.json_response({"rows": rows[:50], "more": len(rows) > 50})

    async def export(self, request):
        where, args = self._query(request)
        lang = request.query.get("lang", "en")
        out = io.StringIO()
        writer = csv.writer(out, delimiter=";")
        writer.writerow(["id", "date_utc", "event", "category", "verdict", "reason", "account", "source", "transport", "ms", "frame", "reply", "bytes_hex", "gaps"])
        for r in self.store.rows(" AND ".join(where), args, 50000, True):
            cells = [r["id"], time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(r["at"])), i18n.label(lang, r), i18n.text(lang, "f." + r["category"]), i18n.text(lang, "o." + r["verdict"]), i18n.reason(lang, r),
                     r.get("account"), r["peer"], r["transport"], r.get("ms"), r.get("raw"), r.get("reply"), r.get("bytes"),
                     i18n.gaps(lang, r)]
            # Une cellule qui commence par = + - @ serait exécutée comme formule par un tableur.
            writer.writerow(["'" + c if isinstance(c, str) and c[:1] in "=+-@\t\r" and c else c for c in cells])
        return web.Response(text="\ufeff" + out.getvalue(), content_type="text/csv", headers={"Content-Disposition": "attachment; filename=vigie-log.csv"})

    async def verify(self, request):
        broken = self.store.verify()
        return web.json_response({"ok": broken is None, "row": broken})

    async def conformity(self, request):
        rows = self.store.rows("json_extract(record,'$.checks') IS NOT NULL AND json_extract(record,'$.peer')<>?", (simulate.SOURCE,))
        return web.json_response(conform.report(rows))

    async def handled(self, request):
        number = int((await request.json())["id"])
        if not 0 < number < 1 << 63:
            return fail(400, "request")
        self.store.set("handled", max(number, self.store.get("handled", 0)))
        self._log(request, "traitee")
        return web.json_response({"ok": True})

    async def mode(self, request):
        mode = (await request.json())["mode"]
        if mode not in MODES:
            return fail(400, "mode")
        self.receiver.mode = mode
        self._log(request, "mode", args=[mode])
        return web.json_response({"ok": True})

    async def chrono(self, request):
        self.receiver.chrono = time.time() if (await request.json())["run"] is True else None
        return web.json_response({"ok": True})

    async def simulate(self, request):
        body = await request.json()
        kind, lang = body["kind"], str(body.get("lang", "en"))
        account, (key, _) = next(iter(self.receiver.accounts.items()))
        if body.get("protect") is True:
            self.receiver.hook(protect.sample(kind, i18n.text(lang, "k." + kind), time.time()), simulate.SOURCE)
            return web.json_response({"ok": True})
        raw = simulate.make(kind, account, key, lang)
        task = asyncio.ensure_future(self.receiver.handle(raw, simulate.SOURCE, "Essai"))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return web.json_response({"ok": True})

    async def stream(self, request):
        if self.streams >= 20:
            return fail(503, "busy")
        response = web.StreamResponse(headers=dict(HEADERS, **{"Content-Type": "text/event-stream", "X-Accel-Buffering": "no"}))
        token, queue = request.cookies.get(COOKIE), asyncio.Queue(100)
        self.streams += 1
        self.receiver.listeners.add(queue)
        try:
            await response.prepare(request)
            while self.auth.valid(token, touch=False):
                try:
                    await response.write(b"data: %d\n\n" % await asyncio.wait_for(queue.get(), 20))
                except asyncio.TimeoutError:
                    await response.write(b": actif\n\n")
        except (ConnectionError, asyncio.CancelledError):
            pass
        finally:
            self.streams -= 1
            self.receiver.listeners.discard(queue)
        return response
