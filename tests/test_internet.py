import asyncio
import struct
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timezone

from vigie import dc09, natpmp, server
from vigie.server import Receiver
from vigie.store import Store

NOW = datetime(2026, 7, 24, 3, 16, 12, tzinfo=timezone.utc)
KEY = bytes(range(16))
CONFIG = {"allow": ["0.0.0.0/0"], "accounts": {"1234": {"key": KEY.hex()}}}


def reply(raw, peer, opened=True):
    r = Receiver(CONFIG, Store(":memory:"), lambda: NOW)
    r.opening = natpmp.Opening(43910, 3910) if opened else None
    return asyncio.run(r.handle(raw, peer, "TCP"))


class Router(asyncio.DatagramProtocol):
    """Petite box de test : answers rend (code, port accordé, adresse)."""

    def __init__(self, code=0, port=None, address="8.8.8.8"):
        self.code, self.port, self.address, self.asked = code, port, address, []

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        head = struct.pack("!BBHL", 0, data[1] + 128, self.code, 1)
        if data[1] == 0:
            return self.transport.sendto(head + bytes(map(int, self.address.split("."))), addr)
        _, inside, port, life = struct.unpack("!HHHL", data[2:])
        self.asked.append((data[1], inside, port, life))
        self.transport.sendto(head + struct.pack("!HHL", inside, self.port or port, life), addr)


def with_router(router, action):
    async def go():
        transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(lambda: router, ("127.0.0.1", 0))
        port = transport.get_extra_info("sockname")[1]
        opening = natpmp.Opening(43910, 3910, "127.0.0.1", lambda *a: natpmp.ask(*a, port=port))
        try:
            return await action(opening)
        finally:
            transport.close()
    return asyncio.run(go())


class Internet(unittest.TestCase):
    def test_only_encrypted_frames_get_a_reply_from_outside(self):
        clear, sealed = dc09.build("SIA-DCS", 1, "1234", "Nri1/BA1", None, NOW), dc09.build("SIA-DCS", 1, "1234", "Nri1/BA1", KEY, NOW)
        strange = dc09.frame(b'"FOO"0001L0#1234[]')
        hidden = dc09.frame(b'"*FOO"0001L0#1234[]')
        for peer in ("8.8.8.8", "::ffff:8.8.8.8"):
            self.assertIn(b'"*ACK"', reply(sealed, peer))
            for raw in (clear, strange, hidden):
                self.assertIsNone(reply(raw, peer))
        self.assertIn(b'"ACK"', reply(clear, "192.168.0.9"))
        self.assertIn(b'"DUH"', reply(strange, "192.168.0.9"))
        self.assertIn(b'"ACK"', reply(clear, "8.8.8.8", opened=False))

    def outside(self):
        r = Receiver(CONFIG, Store(":memory:"), lambda: NOW)
        r.opening = natpmp.Opening(43910, 3910)
        return r, lambda raw, peer: asyncio.run(r.handle(raw, peer, "UDP"))

    def test_noisy_address_is_muted_alone(self):
        r, send = self.outside()
        good = dc09.build("SIA-DCS", 1, "1234", "Nri1/BA1", KEY, NOW)
        for _ in range(server.MAX_IGNORED_PEER):
            self.assertIsNone(send(b"x", "8.8.8.8"))
        self.assertIsNone(send(good, "8.8.8.8"))
        self.assertIsNotNone(send(good, "8.8.4.4"))
        self.assertIsNotNone(send(good, "192.168.0.9"))
        r.strikes_since -= 61
        self.assertIsNotNone(send(good, "8.8.8.8"))

    def test_stored_noise_is_small_and_capped(self):
        r, send = self.outside()
        send(b"\xff" * 4000, "8.8.8.8")
        self.assertEqual(len(r.store.rows()[-1]["bytes"]), 2 * server.MAX_OUTSIDE_BYTES)
        self.assertLess(len(str(r.store.rows()[-1])), 6000)
        r.day, before = server.MAX_OUTSIDE_DAY, len(r.store.rows())
        send(b"x", "8.8.4.4")
        self.assertEqual(len(r.store.rows()), before)
        self.assertIsNotNone(send(dc09.build("SIA-DCS", 1, "1234", "Nri1/BA1", KEY, NOW), "8.8.4.4"))
        self.assertEqual(len(r.store.rows()), before + 1)

    def test_encrypted_frame_without_time_is_ignored(self):
        raw = dc09.frame(b'"*SIA-DCS"0001L0#1234[' + dc09._encrypt(b"#1234|Nri1/BA1]", KEY))
        for peer in ("8.8.8.8", "192.168.0.9"):
            self.assertIsNone(reply(raw, peer))

    def test_local_network_keeps_its_connections(self):
        async def go():
            r = Receiver(CONFIG, Store(":memory:"), lambda: NOW)
            r.opening = natpmp.Opening(43910, 3910)
            r.connections.update({"8.8.8.%d" % i: 8 for i in range(2)})
            closed = {}
            for peer in ("8.8.4.4", "192.168.0.9"):
                reader, writer = asyncio.StreamReader(), mock.Mock()
                writer.get_extra_info.return_value = (peer, 1)
                reader.feed_eof()
                with mock.patch.object(reader, "readuntil", wraps=reader.readuntil) as read:
                    await r.tcp(reader, writer)
                closed[peer] = read.called
            return closed
        self.assertEqual(asyncio.run(go()), {"8.8.4.4": False, "192.168.0.9": True})

    def test_fixed_port_in_tcp_and_udp(self):
        router = Router()
        self.assertEqual(with_router(router, lambda o: o.open()), "8.8.8.8")
        self.assertEqual(router.asked, [(2, 3910, 43910, 3600), (1, 3910, 43910, 3600)])

    def test_other_port_is_given_back(self):
        router = Router(port=50000)
        with self.assertRaises(OSError):
            with_router(router, lambda o: o.open())
        self.assertEqual(router.asked[-1], (2, 3910, 0, 0))

    def test_refusal_and_private_address(self):
        for router in (Router(code=2), Router(address="10.0.0.1")):
            with self.assertRaises(OSError):
                with_router(router, lambda o: o.open())

    def test_gateway(self):
        with tempfile.NamedTemporaryFile("w") as f:
            f.write("Iface\tDestination\tGateway\tFlags\nbr0\t0000A8C0\t00000000\t0001\neth0\t00000000\t0100A8C0\t0003\n")
            f.flush()
            self.assertEqual(natpmp.gateway(f.name), "192.168.0.1")

    def test_generated_key_is_kept(self):
        store, config = Store(":memory:"), {"accounts": {"1234": {"key": "auto"}}}
        first, again = Receiver(config, store), Receiver(config, store)
        self.assertEqual(len(first.generated["1234"]), 32)
        self.assertEqual(first.accounts, again.accounts)


if __name__ == "__main__":
    unittest.main()
