import asyncio
import json
import time
import unittest

from aiohttp.test_utils import TestClient, TestServer

from vigie import codes, protect, simulate
from vigie.auth import Auth, totp
from vigie.server import Receiver
from vigie.store import Store
from vigie.web import COOKIE, Site

KEY = "00112233445566778899AABBCCDDEEFF"
PASSWORD = "phrase de passe d'essai"


class Web(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.now = time.time()
        self.store = Store(":memory:")
        self.receiver = Receiver({"allow": ["127.0.0.0/8"], "accounts": {"1234": {"key": KEY}}}, self.store)
        self.receiver.port = 3910
        self.auth = Auth(self.store, lambda: self.now)
        self.site = Site({"hosts": ["127.0.0.1"], "proxies": ["127.0.0.1/32"]}, self.receiver, self.auth)
        self.client = TestClient(TestServer(self.site.app))
        await self.client.start_server()
        self.origin = str(self.client.make_url("")).rstrip("/")
        self.token = None

    async def asyncTearDown(self):
        await self.client.close()

    async def post(self, path, body, **headers):
        base = {"Origin": self.origin, "Content-Type": "application/json", "Cookie": "%s=%s" % (COOKIE, self.token)}
        r = await self.client.post(path, data=json.dumps(body), headers=dict(base, **headers))
        if COOKIE in r.cookies:
            self.cookie = r.cookies[COOKIE]
            self.token = self.cookie.value
        return r

    async def get(self, path, **headers):
        return await self.client.get(path, headers=dict({"Cookie": "%s=%s" % (COOKIE, self.token)}, **headers))

    def code(self, shift=0):
        return totp(self.store.get("admin")["secret"], int(self.now // 30) + shift)

    async def install(self):
        setup = self.auth.setup_code
        secret = (await (await self.post("/api/setup", {"setup": setup})).json())["secret"]
        r = await self.post("/api/setup/finish", {"setup": setup, "password": PASSWORD, "code": totp(secret, int(self.now // 30))})
        self.assertEqual(r.status, 200)

    async def settle(self):
        while self.site.tasks:
            await asyncio.sleep(0.01)

    async def test_totp_reference(self):
        # RFC 6238, annexe B, tronqué à six chiffres
        self.assertEqual(totp("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59 // 30), "287082")

    async def test_everything_private_needs_a_session(self):
        for path in ("state", "key", "hook", "journal", "export.csv", "verify", "stream"):
            self.assertEqual((await self.get("/api/" + path)).status, 401, path)
        for path in ("handled", "mode", "chrono", "simulate", "logout"):
            self.assertEqual((await self.post("/api/" + path, {})).status, 401, path)
        self.assertEqual(self.store.rows(), [])

    async def test_huge_numbers_are_refused(self):
        await self.install()
        for number in (1 << 80, 0, -1):
            self.assertEqual((await self.post("/api/handled", {"id": number})).status, 400)
        self.assertEqual((await self.get("/api/journal?before=%d" % (1 << 80))).status, 400)
        self.assertEqual((await self.get("/api/state")).status, 200)

    async def test_headers_on_every_answer(self):
        for path in ("/", "/app.js", "/api/session", "/api/state", "/rien", "/static/../auth.py"):
            r = await self.get(path)
            self.assertIn("default-src 'none'", r.headers.get("Content-Security-Policy", ""), path)
            self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual((await self.get("/rien")).status, 401)

    async def test_foreign_host_and_origin(self):
        self.assertEqual((await self.get("/", Host="pirate.example")).status, 421)
        self.assertEqual((await self.post("/api/login", {}, Origin="https://pirate.example")).status, 403)
        self.assertEqual((await self.post("/api/login", {}, Origin="")).status, 403)
        self.assertEqual((await self.post("/api/login", {}, **{"Content-Type": "text/plain"})).status, 403)

    async def test_setup_then_login_then_logout(self):
        self.assertEqual((await self.post("/api/setup", {"setup": "faux"})).status, 401)
        await self.install()
        self.assertTrue(self.cookie["secure"] and self.cookie["httponly"])
        self.assertEqual(self.cookie["samesite"], "Strict")
        self.assertEqual((await self.get("/api/state")).status, 200)
        self.assertNotIn(PASSWORD, "".join(self.store.db.iterdump()))
        old = self.token
        self.assertEqual((await self.post("/api/logout", {})).status, 200)
        self.token = old
        self.assertEqual((await self.get("/api/state")).status, 401)
        self.assertEqual((await self.post("/api/setup", {"setup": "None"})).status, 401)
        # Le code de l'installation a déjà servi.
        self.assertEqual((await self.post("/api/login", {"password": PASSWORD, "code": self.code()})).status, 401)
        self.now += 30
        self.assertEqual((await self.post("/api/login", {"password": "mauvais", "code": self.code()})).status, 401)
        self.assertEqual((await self.post("/api/login", {"password": PASSWORD, "code": self.code()})).status, 200)

    async def test_lockout_uses_the_real_address(self):
        await self.install()
        self.now += 60
        good = {"password": PASSWORD, "code": self.code()}
        for i in range(5):
            r = await self.post("/api/login", {"password": "x", "code": "0"}, **{"X-Forwarded-For": "9.9.9.%d, 192.0.2.7" % i})
            self.assertEqual(r.status, 401)
        self.assertEqual((await self.post("/api/login", good, **{"X-Forwarded-For": "192.0.2.7"})).status, 429)
        self.assertEqual((await self.post("/api/login", good, **{"X-Forwarded-For": "192.0.2.8"})).status, 200)
        self.assertEqual(self.store.rows("json_extract(record,'$.verdict')='bloquee'")[0]["peer"], "192.0.2.7")

    async def test_sessions_expire(self):
        await self.install()
        self.now += 7199
        self.assertEqual((await self.get("/api/state", **{"X-Auto": "1"})).status, 200)
        self.now += 2
        self.assertEqual((await self.get("/api/state")).status, 401)

    async def test_simulated_frames(self):
        await self.install()
        for kind in list(simulate.PAYLOADS) + list(simulate.ERRORS):
            self.assertEqual((await self.post("/api/simulate", {"kind": kind})).status, 200, kind)
        await self.settle()
        rows = [r for r in self.store.rows() if r["kind"] != "acces"]
        self.assertEqual([r["kind"] for r in rows[:12]], list(simulate.PAYLOADS))
        self.assertEqual([r["verdict"] for r in rows], ["ack"] * 12 + ["ignoree", "nak", "ignoree"])
        state = await (await self.get("/api/state")).json()
        self.assertEqual(sum(s["count"] for s in state["signals"]), 0)
        self.assertEqual((state["stats"]["total"], state["stats"]["refus"]), (15, 3))
        self.assertNotIn(KEY, json.dumps(state))
        self.assertEqual((await self.post("/api/simulate", {"kind": "rien"})).status, 400)
        self.assertEqual((await self.post("/api/simulate", [])).status, 400)

    async def hook(self, body, token=None, **headers):
        auth = {"Authorization": "Bearer " + (token or self.site.token)}
        return await self.client.post("/api/protect", data=body if isinstance(body, (str, bytes)) else json.dumps(body), headers=dict(auth, **headers))

    async def test_protect_webhook(self):
        await self.install()
        body = {"alarm": {"name": "Jardin", "sources": [], "conditions": [{"condition": {"type": "is", "source": "person"}}],
                          "triggers": [{"key": "person", "device": "0123456789AB"}], "thumbnail": "x" * 5000}, "timestamp": 1}
        self.assertEqual((await self.hook(body)).status, 200)
        row = self.store.rows("json_extract(record,'$.transport')='Webhook'")[0]
        self.assertEqual((row["kind"], row["category"], row["events"][0]["text"], row["events"][0]["zone"]), ("personne", "autre", "Jardin", "0123456789AB"))
        self.assertNotIn("xxx", row["raw"])
        body["alarm"]["triggers"] = [{"key": "sensorWaterLeak"}]
        self.assertEqual((await self.hook(body, **{"Content-Type": "text/plain"})).status, 200)
        state = await (await self.get("/api/state")).json()
        self.assertEqual({s["kind"]: s["count"] for s in state["protect"] if s["count"]}, {"personne": 1, "fuite": 1})
        self.assertEqual((sum(s["count"] for s in state["signals"]), state["stats"]["total"], state["last"]), (0, 0, None))
        self.assertEqual(state["alarm"]["kind"], "fuite")
        self.assertNotIn(self.site.token, json.dumps(state))
        found = await (await self.get("/api/journal?filter=protect")).json()
        self.assertEqual(len(found["rows"]), 2)
        self.assertEqual((await (await self.get("/api/hook")).json())["token"], self.site.token)

    async def test_protect_webhook_refusals(self):
        good = protect.sample("personne", "x", 1)
        for token in ("faux", "é", self.site.token + "x"):
            self.assertEqual((await self.hook(good, token.encode().decode("latin-1"))).status, 401)
        self.assertEqual((await self.client.post("/api/protect", data=good)).status, 401)
        self.assertEqual((await self.client.get("/api/protect")).status, 405)
        for bad in (b"", b"\xff", "[]", "{}", '{"alarm":[]}', "[" * 100000):
            self.assertEqual((await self.hook(bad)).status, 400, bad[:20])
        self.assertEqual((await self.hook(b"x" * ((4 << 20) + 1))).status, 413)
        self.assertEqual({r["verdict"] for r in self.store.rows()} - {"bloquee", "ignoree"}, set())
        odd = {"alarm": {"triggers": [{"key": 5}, 3, {"key": "somethingNew"}], "conditions": 0}}
        self.assertEqual((await self.hook(odd)).status, 200)
        self.assertEqual([e["code"] for e in self.store.rows()[-1]["events"]], ["5", "somethingNew"])
        self.assertIn(429, [(await self.hook(good)).status for _ in range(241)])

    async def test_protect_simulations(self):
        await self.install()
        for kind in protect.KINDS:
            self.assertEqual((await self.post("/api/simulate", {"kind": kind, "protect": True, "lang": "fr"})).status, 200, kind)
        rows = self.store.rows("json_extract(record,'$.transport')='Webhook'")
        self.assertEqual([r["kind"] for r in rows], list(protect.KINDS))
        state = await (await self.get("/api/state")).json()
        self.assertEqual(sum(s["count"] for s in state["protect"]), 0)

    async def test_alarm_ends_by_restore_or_by_hand(self):
        await self.install()

        async def alarm(*kinds):
            for kind in kinds:
                await self.post("/api/simulate", {"kind": kind})
                await self.settle()
            return (await (await self.get("/api/state")).json())["alarm"]
        first = await alarm("intrusion")
        self.assertEqual(first["label"], "intrusion")
        self.assertIsNone(await alarm("fin"))
        second = await alarm("intrusion")
        await self.post("/api/handled", {"id": second["id"]})
        self.assertIsNone(await alarm())

    async def test_journal_filter_search_pages_export(self):
        await self.install()
        self.store.add(kind="acces", category="refus", verdict="bloquee", peer="=1+1", transport="TCP", label='100% "piégé"', reason="")
        for i in range(60):
            self.receiver.publish(kind="test", category="autre", verdict="ack", peer="x", transport="TCP", label="Ligne %d" % i, reason="")
        page = await (await self.get("/api/journal")).json()
        self.assertEqual((len(page["rows"]), page["more"]), (50, True))
        rest = await (await self.get("/api/journal?before=%d" % page["rows"][-1]["id"])).json()
        self.assertEqual((len(rest["rows"]), rest["more"]), (12, False))
        for query, count in (("filter=refus", 1), ("q=100%25", 1), ("q=%22pi%C3%A9g%C3%A9", 1), ("q=l_gne", 0), ("q=' OR 1=1", 0)):
            self.assertEqual(len((await (await self.get("/api/journal?" + query)).json())["rows"]), count, query)
        self.assertIn("'=1+1", await (await self.get("/api/export.csv")).text())
        self.assertEqual((await (await self.get("/api/verify")).json())["ok"], True)

    async def test_mode_chrono_stream(self):
        await self.install()
        stream = await self.get("/api/stream")
        await self.post("/api/chrono", {"run": True})
        await self.post("/api/simulate", {"kind": "intrusion"})
        self.assertTrue((await asyncio.wait_for(stream.content.readline(), 2)).startswith(b"data: "))
        await self.settle()
        state = await (await self.get("/api/state")).json()
        self.assertEqual((state["chrono"], state["chronos"][0]["label"]), (None, "Front door"))
        await self.post("/api/mode", {"mode": "silence"})
        self.assertEqual((await (await self.get("/api/state")).json())["mode"], "silence")
        self.receiver._until = 0
        self.assertEqual((await (await self.get("/api/state")).json())["mode"], "auto")
        self.assertEqual((await self.post("/api/mode", {"mode": "x"})).status, 400)


class Codes(unittest.TestCase):
    def test_contact_id(self):
        for code, qualifier, kind in (("130", "1", "intrusion"), ("130", "3", "fin"), ("401", "1", "desarmement"), ("401", "3", "armement"),
                                      ("110", "1", "incendie"), ("137", "1", "sabotage"), ("302", "1", "batterie"), ("154", "1", "fuite"), ("162", "1", "monoxyde"), ("301", "1", "panne"), ("158", "1", "mesure"), ("602", "1", "test"), ("999", "1", "autre")):
            self.assertEqual(codes.classify("ADM-CID", code, qualifier), kind, code)

    def test_sia(self):
        for code, kind in (("BA", "intrusion"), ("BR", "fin"), ("CL", "armement"), ("WA", "fuite"), ("GA", "monoxyde"), ("AT", "panne"), ("WR", "retablissement"), ("ZZ", "autre")):
            self.assertEqual(codes.classify("SIA-DCS", code), kind)
