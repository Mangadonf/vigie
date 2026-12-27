"""Ouverture d'un port fixe sur la box par NAT-PMP (RFC 6886), que les box offrent avec l'UPnP."""
import asyncio
import ipaddress
import logging
import socket
import struct

log = logging.getLogger("vigie")
LIFETIME = 3600  # la box referme seule le port si Vigie ne renouvelle plus
UDP, TCP = 1, 2


def gateway(path="/proc/net/route"):
    """Adresse de la box, lue dans la table de routage de Linux."""
    with open(path) as f:
        for line in list(f)[1:]:
            _, target, via, flags = line.split()[:4]
            if target == "00000000" and int(flags, 16) & 2:
                return socket.inet_ntoa(struct.pack("<L", int(via, 16)))
    raise OSError("no default gateway")


class _Reply(asyncio.DatagramProtocol):
    def __init__(self):
        self.data = asyncio.get_running_loop().create_future()

    def datagram_received(self, data, addr):
        if not self.data.done():
            self.data.set_result(data)

    def error_received(self, exc):
        if not self.data.done():
            self.data.set_exception(exc)


async def ask(host, op, body, size, port=5351):
    """Envoie une demande et rend la fin de la réponse. La socket connectée n'écoute que la box."""
    transport, reply = await asyncio.get_running_loop().create_datagram_endpoint(_Reply, remote_addr=(host, port))
    try:
        for wait in (0.5, 1, 2, 4):
            transport.sendto(struct.pack("!BB", 0, op) + body)
            try:
                data = await asyncio.wait_for(asyncio.shield(reply.data), wait)
                break
            except asyncio.TimeoutError:
                pass
        else:
            raise OSError("no answer from the router")
    finally:
        reply.data.cancel()
        transport.close()
    if len(data) < 4 or data[1] != op + 128:
        raise OSError("unexpected answer from the router")
    code = struct.unpack("!H", data[2:4])[0]
    if code or len(data) != size:
        raise OSError("request refused by the router (code %d)" % code)
    return data[8:]


class Opening:
    """Garde le port ouvert en TCP et UDP, toujours sous le même numéro."""

    def __init__(self, port, inside, host=None, ask=ask):
        self.port, self.inside, self.host, self.ask = port, inside, host, ask
        self.address = None  # adresse publique quand le port est ouvert

    async def _map(self, op, port, lifetime):
        body = struct.pack("!HHHL", 0, self.inside, port, lifetime)
        return struct.unpack("!HHL", await self.ask(self.host or gateway(), op, body, 16))

    async def open(self):
        for op in (TCP, UDP):
            _, port, life = await self._map(op, self.port, LIFETIME)
            if port != self.port or not life:
                await self._map(op, 0, 0)
                raise OSError("port %d is already taken on the router" % self.port)
        address = ipaddress.ip_address(await self.ask(self.host or gateway(), 0, b"", 12))
        if not address.is_global:
            raise OSError("the router has no public address")
        return str(address)

    async def close(self):
        for op in (TCP, UDP):
            try:
                await self._map(op, 0, 0)
            except (OSError, ValueError):
                pass
        self.address = None

    async def run(self):
        while True:
            try:
                address = await self.open()
                if address != self.address:
                    log.info("port %d is open on the router (TCP and UDP), encrypted frames only", self.port)
                self.address = address
            except (OSError, ValueError) as e:
                self.address = None
                log.warning("port %d not opened: %s", self.port, e)
            await asyncio.sleep(LIFETIME // 2 if self.address else 60)
