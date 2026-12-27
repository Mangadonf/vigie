import asyncio
import unittest
from datetime import timedelta

from vigie import conform, dc09
from tests.test_vigie import KEY, NOW, UNIFI, receiver


def frame(seq, text="A", shift=0, **more):
    return dc09.build("SIA-DCS", seq, "1234", "Nri1/BA1^%s" % text, now=NOW + timedelta(seconds=shift), **more)


def run(*raws):
    r = receiver()
    for raw in raws:
        asyncio.run(r.handle(raw, "192.0.2.1", "TCP"))
    return r.store.rows()


def bad(row):
    return [c[0] for c in row["checks"] if not c[1]]


class Conformity(unittest.TestCase):
    def test_published_unifi_frame_has_no_gap(self):
        row = run(UNIFI)[0]
        self.assertEqual(bad(row), [])
        self.assertEqual(bytes.fromhex(row["bytes"]), UNIFI)

    def test_each_gap_is_named(self):
        good = frame(5)
        self.assertEqual(bad(run(good[1:])[0]), ["debut"])
        self.assertEqual(bad(run(b"\n0000" + good[5:])[0]), ["crc"])
        self.assertEqual(bad(run(good[:5] + b"0001" + good[9:])[0]), ["longueur"])
        self.assertEqual(bad(run(frame(0))[0]), ["sequence"])
        self.assertEqual(bad(run(frame(5, shift=-3600))[0]), ["heure"])
        self.assertEqual(bad(run(dc09.frame(b'"SIA-DCS"0001L0#12[#12|Nri1/BA1]'))[0]), ["compte"])
        self.assertEqual(bad(run(dc09.frame(b'"*SIA-DCS"0001L0#ABCD[ABC'))[0]), ["chiffre"])
        self.assertEqual(bad(run(dc09.frame(b'"SIA-DCS"0001L0#1234[#1234|??]'))[0]), ["contenu"])

    def test_sequence_order(self):
        rows = run(frame(9999), frame(1, "B"), frame(1, "B", 3), frame(2, "B", 3), frame(9, "C"))
        self.assertEqual([bad(r) for r in rows], [[], [], [], ["renvoi"], ["suite"]])
        self.assertEqual(rows[2]["repeat"]["times"], 2)

    def test_encrypted_frame(self):
        raw = dc09.build("SIA-DCS", 1, "ABCD", "Nri1/BA1", bytes.fromhex(KEY), NOW)
        row = run(raw)[0]
        self.assertIn(["chiffre", True, []], row["checks"])

    def test_report(self):
        rules = {r["rule"]: r for r in conform.report(run(UNIFI, frame(0)))["rules"]}
        self.assertEqual((rules["sequence"]["good"], rules["sequence"]["bad"]), (1, 1))
        self.assertFalse(rules["heure"]["read"])

    def test_frame_without_end_is_kept(self):
        async def go():
            r = receiver()
            server, udp, port = await r.start("127.0.0.1", 0)
            _, w = await asyncio.open_connection("127.0.0.1", port)
            w.write(frame(1)[:-1])
            w.close()
            await asyncio.sleep(0.1)
            server.close()
            udp.close()
            return r.store.rows()
        rows = asyncio.run(go())
        self.assertEqual((len(rows), rows[0]["verdict"]), (1, "ignoree"))
        self.assertEqual(bytes.fromhex(rows[0]["bytes"]), frame(1)[:-1])
