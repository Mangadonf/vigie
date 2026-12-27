import asyncio
import unittest
from datetime import datetime, timedelta, timezone

from vigie import dc09
from vigie.server import Receiver
from vigie.store import Store

NOW = datetime(2026, 7, 24, 3, 16, 12, tzinfo=timezone.utc)
UNIFI = b'\n1B92005B"SIA-DCS"0003L0#1234[#1234|Nri0/BA420^Front Door Alarms - SIA CMS Test]_03:16:10,07-24-2026\r'
KEY = "00112233445566778899AABBCCDDEEFF"
CONFIG = {"allow": ["127.0.0.0/8"], "accounts": {"1234": {"key": None}, "ABCD": {"key": KEY, "require_encryption": True}}}


def receiver():
    return Receiver(CONFIG, Store(":memory:"), lambda: NOW)


def judge(raw, mode="auto"):
    r = receiver()
    r.mode = mode
    return asyncio.run(r.handle(raw, "127.0.0.1", "TCP")), r.store.rows()[-1]


class Codec(unittest.TestCase):
    def test_crc_reference(self):
        self.assertEqual(dc09.crc16(b"123456789"), 0xBB3D)

    def test_published_frames(self):
        m = dc09.parse(UNIFI)
        self.assertEqual((m.seq, m.account, m.events[0].code, m.events[0].zone), ("0003", "1234", "BA", "420"))
        self.assertEqual(m.events[0].text, "Front Door Alarms - SIA CMS Test")
        m = dc09.parse(b'\nB3680040"ADM-CID"0001L000000#1234[#1234|1140 00 007]_22:49:34,01-22-2012\r')
        self.assertEqual((m.events[0].qualifier, m.events[0].code, m.events[0].zone), ("1", "140", "007"))

    def test_encryption_all_key_sizes(self):
        for size in (16, 24, 32):
            for text in ("", "x", "xx" * 7, "é" * 9):
                key = bytes(range(size))
                raw = dc09.build("SIA-DCS", 7, "ABCD", "Nri1/BA12^%s^" % text, key, NOW)
                self.assertNotIn(b"Nri", raw)
                m = dc09.parse(raw, lambda a: key)
                self.assertEqual((m.events[0].code, m.events[0].text, m.timestamp), ("BA", text, NOW))

    def test_every_corrupted_byte_is_dropped(self):
        for i in range(1, len(UNIFI) - 1):
            raw = bytearray(UNIFI)
            raw[i] ^= 1
            with self.assertRaises(dc09.FrameError):
                dc09.parse(bytes(raw))


class Rules(unittest.TestCase):
    def test_ack(self):
        reply, row = judge(UNIFI)
        self.assertEqual(reply, b'\n37F00026"ACK"0003L0#1234[]_03:16:12,07-24-2026\r')
        self.assertEqual(row["verdict"], "ack")

    def test_encrypted_ack(self):
        reply, _ = judge(dc09.build("NULL", 0, "ABCD", key=bytes.fromhex(KEY), now=NOW))
        head, cipher = dc09.unframe(reply).split(b"[")
        self.assertEqual(head, b'"*ACK"0000L0#ABCD')
        self.assertEqual(dc09._decrypt(cipher.decode(), bytes.fromhex(KEY)), (b"]_03:16:12,07-24-2026", True))

    def test_time_window(self):
        # Seules les trames chiffrées sont refusées pour leur heure, comme dans la bibliothèque publiée par la SIA.
        for shift, kind in ((-41, b"NAK"), (-40, b"ACK"), (20, b"ACK"), (21, b"NAK")):
            when = NOW + timedelta(seconds=shift)
            self.assertIn(kind, judge(dc09.build("SIA-DCS", 1, "ABCD", "Nri1/BA1", bytes.fromhex(KEY), when))[0])
            self.assertIn(b"ACK", judge(dc09.build("SIA-DCS", 1, "1234", "Nri1/BA1", None, when))[0])
        late = dc09.build("SIA-DCS", 1, "ABCD", "Nri1/BA1", bytes.fromhex(KEY), NOW - timedelta(hours=1))
        self.assertEqual(dc09.unframe(judge(late)[0]), b'"NAK"0000R0L0A0[]_03:16:12,07-24-2026')

    def test_link_test_without_bar(self):
        key = bytes.fromhex(KEY)
        enc = dc09._cipher(key).encryptor()
        body = enc.update(b"x" * 11 + b"]_03:16:12,07-24-2026") + enc.finalize()
        reply, row = judge(dc09.frame(b'"*NULL"0001L0#ABCD[' + body.hex().upper().encode()))
        self.assertIn(b'"*ACK"', reply)
        self.assertIn(["barre", False, []], row["checks"])

    def test_silent_drops(self):
        self.assertIsNone(judge(UNIFI.replace(b"1B92", b"0000"))[0])
        self.assertIsNone(judge(dc09.build("SIA-DCS", 1, "ABCD", "Nri0/BA1", bytes(16), NOW))[0])

    def test_duh(self):
        self.assertIn(b'"DUH"0001L0#', judge(dc09.build("XSIA", 1, "1234", "x", now=NOW))[0])

    def test_no_reply_to_strangers(self):
        for account, reason in (("9999", "compte_inconnu"), ("ABCD", "chiffrement")):
            reply, row = judge(dc09.build("SIA-DCS", 1, account, "Nri0/BA1", now=NOW))
            self.assertEqual((reply, row["verdict"], row["reason"]), (None, "ignoree", reason))

    def test_ack_without_timestamp(self):
        reply, _ = judge(dc09.frame(b'"ADM-CID"0001L0#1234[#1234|1130 00 007]'))
        self.assertEqual(dc09.unframe(reply), b'"ACK"0001L0#1234[]')

    def test_modes(self):
        self.assertIsNone(judge(UNIFI, "silence")[0])
        self.assertIn(b"NAK", judge(UNIFI, "nak")[0])
        self.assertIn(b"DUH", judge(UNIFI, "duh")[0])

    def test_retransmission(self):
        r = receiver()

        async def go():
            return [await r.handle(UNIFI, "127.0.0.1", "TCP") for _ in range(2)]
        a, b = asyncio.run(go())
        self.assertEqual(a, b)
        self.assertEqual([x["reason"] for x in r.store.rows()], ["", "doublon"])

    def test_allow_list(self):
        r = receiver()
        self.assertTrue(r.allowed("127.0.0.1") and r.allowed("::ffff:127.0.0.1"))
        self.assertFalse(r.allowed("8.8.8.8") or r.open_to_all)

    def test_any_address(self):
        r = Receiver(dict(CONFIG, allow=["0.0.0.0/0"]), Store(":memory:"))
        self.assertTrue(r.allowed("8.8.8.8") and r.open_to_all)

    def test_flood(self):
        r = receiver()

        async def go():
            for _ in range(50):
                await r.handle(b"parasite\r", "8.8.8.8", "TCP")
            return await r.handle(UNIFI, "8.8.8.8", "TCP")
        self.assertIn(b"ACK", asyncio.run(go()))
        rows = r.store.rows()
        self.assertEqual([x["verdict"] for x in rows].count("ignoree"), 20)
        self.assertEqual([x["verdict"] for x in rows].count("ack"), 1)


class Network(unittest.TestCase):
    def test_tcp_and_udp(self):
        async def go():
            r = receiver()
            server, udp, port = await r.start("127.0.0.1", 0)
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(UNIFI[:30])
            await asyncio.sleep(.05)
            writer.write(UNIFI[30:])
            tcp = await asyncio.wait_for(reader.readuntil(b"\r"), 2)
            writer.write(b"A" * 9000)
            closed = await asyncio.wait_for(reader.read(), 2)
            got = asyncio.get_running_loop().create_future()

            class Client(asyncio.DatagramProtocol):
                def connection_made(self, t):
                    t.sendto(UNIFI)

                def datagram_received(self, data, addr):
                    got.set_result(data)
            await asyncio.get_running_loop().create_datagram_endpoint(Client, remote_addr=("127.0.0.1", port))
            answer = await asyncio.wait_for(got, 2)
            server.close()
            udp.close()
            return tcp, closed, answer
        tcp, closed, udp = asyncio.run(go())
        self.assertEqual((tcp, closed, udp), (b'\n37F00026"ACK"0003L0#1234[]_03:16:12,07-24-2026\r', b"", b'\n37F00026"ACK"0003L0#1234[]_03:16:12,07-24-2026\r'))


class Seal(unittest.TestCase):
    def test_tampering_is_seen(self):
        s = Store(":memory:")
        for i in range(3):
            s.add(n=i)
        self.assertIsNone(s.verify())
        s.db.execute("UPDATE journal SET record='{\"n\": 9}' WHERE id=2")
        self.assertEqual(s.verify(), 2)


if __name__ == "__main__":
    unittest.main()
