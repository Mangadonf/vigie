"""Récepteur DC-09 en TCP et UDP."""
import asyncio
import ipaddress
import logging
import secrets
import time
from collections import Counter, OrderedDict
from datetime import datetime, timezone

from . import codes, conform, dc09, protect

log = logging.getLogger("vigie")
MODES = ("auto", "nak", "duh", "silence", "lent")
MAX_TCP, MAX_TCP_PEER = 32, 8  # connexions ouvertes, en tout et par adresse
MAX_TCP_OUTSIDE = 16  # part ouverte à Internet : le reste est gardé pour le réseau local
MAX_IGNORED, MAX_IGNORED_PEER = 200, 20  # trames sans réponse gardées par minute, en tout et par adresse
MAX_OUTSIDE_DAY, MAX_OUTSIDE_BYTES = 2000, 512  # trames d'Internet sans réponse : lignes par jour, octets gardés
MAX_HOOKS = 240  # webhooks de Protect par minute
MODE_SECONDS = 600  # un essai oublié se termine seul


class Receiver:
    def __init__(self, config, store, clock=lambda: datetime.now(timezone.utc)):
        self.store, self.clock = store, clock
        self.allow = [ipaddress.ip_network(n) for n in config.get("allow", [])]
        self.past, self.future = config.get("window_past", 40), config.get("window_future", 20)
        self.accounts, self.generated = {}, {}
        self.opening = None  # ouverture sur la box, si elle est demandée
        for number, a in config["accounts"].items():
            text = a.get("key")
            if text == "auto":
                # Clé tirée au premier lancement, gardée dans la base et montrée seulement après connexion.
                text = store.get("key." + number.upper())
                if not text:
                    text = secrets.token_hex(16).upper()
                    store.set("key." + number.upper(), text)
                self.generated[number.upper()] = text
            key = dc09.parse_key(text)
            if a.get("require_encryption") and not key:
                raise ValueError("account %s: encryption required but no key" % number)
            self.accounts[number.upper()] = (key, bool(a.get("require_encryption")))
        self._mode, self._until, self.delay = "auto", 0, 15
        self.chrono = None
        self.listeners = set()
        self.refused = OrderedDict()
        self.seen = OrderedDict()
        self.conformity = conform.Conformity()
        self.connections = Counter()
        self.ignored, self.ignored_since = Counter(), 0
        self.strikes, self.strikes_since = Counter(), 0  # trames ignorées par adresse d'Internet
        self.day, self.day_since = 0, 0
        self.hooks, self.hooks_since = 0, 0

    @property
    def mode(self):
        if self._mode != "auto" and time.monotonic() > self._until:
            self._mode = "auto"
        return self._mode

    @mode.setter
    def mode(self, value):
        if value not in MODES:
            raise ValueError(value)
        self._mode, self._until = value, time.monotonic() + MODE_SECONDS

    @property
    def mode_left(self):
        return max(0, round(self._until - time.monotonic())) if self.mode != "auto" else 0

    def publish(self, **record):
        row = self.store.add(**record)
        for queue in list(self.listeners):
            if not queue.full():
                queue.put_nowait(row["id"])
        return row

    def refuse(self, peer, transport, label="adresse"):
        """Note une adresse refusée, au plus une fois par minute et par adresse."""
        now = time.monotonic()
        if self.refused.get(peer, -60) > now - 60:
            return
        self.refused[peer] = now
        self.refused.move_to_end(peer)
        while len(self.refused) > 1000:
            self.refused.popitem(last=False)
        if sum(t > now - 60 for t in self.refused.values()) <= 20:
            self.publish(kind="acces", category="refus", verdict="bloquee", peer=peer, transport=transport,
                         label=label, reason="coupee")

    def allowed(self, peer):
        ip = ipaddress.ip_address(peer)
        ip = getattr(ip, "ipv4_mapped", None) or ip
        return any(ip in net for net in self.allow)

    def outside(self, peer):
        """Vrai pour une trame venue d'Internet par le port ouvert sur la box."""
        try:
            ip = ipaddress.ip_address(peer)
        except ValueError:
            return False
        ip = getattr(ip, "ipv4_mapped", None) or ip
        return self.opening is not None and not ip.is_private

    @property
    def open_to_all(self):
        return any(not n.prefixlen for n in self.allow)

    def _flood(self, peer):
        """Vrai si trop de trames ignorées arrivent : elles ne sont plus écrites, le disque reste protégé."""
        now = time.monotonic()
        if now - self.ignored_since > 60:
            self.ignored, self.ignored_since = Counter(), now
        if sum(self.ignored.values()) >= MAX_IGNORED or self.ignored[peer] >= MAX_IGNORED_PEER:
            return True
        self.ignored[peer] += 1
        return False

    def _muted(self, peer):
        """Vrai si cette adresse d'Internet a envoyé trop de trames invalides : plus rien n'est lu pendant une minute."""
        now = time.monotonic()
        if now - self.strikes_since > 60:
            self.strikes, self.strikes_since = Counter(), now
        return self.strikes[peer] >= MAX_IGNORED_PEER

    def _strike(self, peer):
        """Compte une trame invalide venue d'Internet. Vrai si le quota d'écriture du jour est atteint."""
        now = time.monotonic()
        if peer in self.strikes or len(self.strikes) < 10000:
            self.strikes[peer] += 1
        if now - self.day_since > 86400:
            self.day, self.day_since = 0, now
        if self.day >= MAX_OUTSIDE_DAY:
            return True
        self.day += 1
        return False

    def _duplicate(self, msg):
        ident, now = (msg.account, msg.seq, msg.data, msg.timestamp), time.monotonic()
        while self.seen and next(iter(self.seen.values())) < now - 300:
            self.seen.popitem(last=False)
        known = ident in self.seen
        self.seen[ident] = now
        self.seen.move_to_end(ident)
        if len(self.seen) > 10000:
            self.seen.popitem(last=False)
        return known

    def _judge(self, raw, peer):
        """Rend (verdict, motif, message, réponse). Un motif est un code, suivi de ses valeurs."""
        now = self.clock()
        try:
            msg = dc09.parse(raw, lambda a: self.accounts.get(a, (None, False))[0])
        except dc09.FrameError as e:
            return "ignoree", [e.reason, *e.details], None, None
        except dc09.NotUnderstood as e:
            # Chiffrée mais sans heure valide : rien ne prouve que l'expéditeur a la clé, donc aucune réponse.
            if e.message.encrypted and e.reason == "horodatage":
                return "ignoree", [e.reason], e.message, None
            if self.outside(peer) and not (e.message.encrypted and e.message.token in dc09.SUPPORTED):
                return "ignoree", ["chiffrement"], e.message, None
            return "duh", [e.reason], e.message, dc09.duh(e.message)
        if msg.account not in self.accounts:
            return "ignoree", ["compte_inconnu"], msg, None
        key, strict = self.accounts[msg.account]
        # Depuis Internet, seule une trame chiffrée obtient une réponse : le port paraît muet aux curieux.
        if (strict or self.outside(peer)) and not msg.encrypted:
            return "ignoree", ["chiffrement"], msg, None
        # Une trame en clair est acceptée malgré son heure ; l'écart est noté dans le bilan de conformité.
        if msg.encrypted and not dc09.in_window(msg, now, self.past, self.future):
            return "nak", ["horloge", round((msg.timestamp - now).total_seconds())], msg, dc09.nak(now)
        if self.mode == "nak":
            return "nak", ["essai"], msg, dc09.nak(now)
        if self.mode == "duh":
            return "duh", ["essai"], msg, dc09.duh(msg)
        if self.mode == "silence":
            return "silence", ["essai"], msg, None
        # Une retransmission est acquittée de nouveau, sans compter comme un nouvel événement.
        return "ack", ["doublon"] if self._duplicate(msg) else [""], msg, dc09.ack(msg, key, now)

    async def handle(self, raw, peer, transport, received=None):
        """Traite une trame. received garde les octets exacts si des parasites la précédaient."""
        start, now = time.perf_counter(), self.clock()
        outside = self.outside(peer)
        if outside and self._muted(peer):
            return None
        verdict, (why, *args), msg, reply = self._judge(raw, peer)
        if verdict == "ignoree" and (self._flood(peer) | (outside and self._strike(peer))):
            return None
        kept = MAX_OUTSIDE_BYTES if outside and verdict == "ignoree" else None
        # Le journal est écrit avant l'acquittement : un ACK garantit que l'événement est conservé.
        kinds = [codes.classify(msg.token, e.code, e.qualifier) for e in msg.events] if msg and not kept else []
        if msg and msg.token == "NULL":
            kinds = ["liaison"]
        alarm = next((k for k in kinds if k in codes.ALARMS), None)
        kind = alarm or (kinds[0] if kinds else "illisible")
        accepted = verdict == "ack"
        if accepted and alarm and self.chrono and why != "doublon":
            place = next((e.text or "Zone " + e.zone for e in msg.events if e.text or e.zone), "")
            self.store.add_chrono(place[:80], round(time.time() - self.chrono, 1))
            self.chrono = None
        late = None
        if msg and msg.timestamp:
            late = 0 if dc09.in_window(msg, now, self.past, self.future) else round((msg.timestamp - now).total_seconds())
        checks, repeat = self.conformity.check(raw, msg, peer, why, late)
        self.publish(
            checks=checks, repeat=repeat, bytes=(received or raw)[:kept].hex(),
            kind=kind, label=kind, args=args, kinds=kinds, data=msg.data[:kept] if msg else None,
            category="refus" if not accepted else "alarme" if alarm else "autre",
            peer=peer, transport=transport, verdict=verdict, reason=why,
            raw=raw[:kept].decode("utf-8", "backslashreplace").strip("\r\n"),
            reply=reply.decode("latin-1").strip("\r\n") if reply else None,
            ms=round((time.perf_counter() - start) * 1000, 2), mode=self.mode,
            token=msg.token if msg else None, seq=msg.seq if msg else None,
            account=msg.account if msg else None, encrypted=msg.encrypted if msg else None,
            sent=msg.timestamp.isoformat() if msg and msg.timestamp else None,
            events=[vars(e) for e in msg.events] if msg and not kept else [], extended=msg.extended if msg and not kept else [])
        log.info("%s %s %s %s", peer, transport, verdict, why)
        if reply and verdict == "ack" and self.mode == "lent":
            await asyncio.sleep(self.delay)
        return reply

    def hook(self, body, peer):
        """Journalise un webhook de Protect. Rend False s'il en arrive trop."""
        start, now = time.perf_counter(), time.monotonic()
        event = protect.read(body)
        if now - self.hooks_since > 60:
            self.hooks, self.hooks_since = 0, now
        self.hooks += 1
        if self.hooks > MAX_HOOKS:
            return False
        self.publish(label=event["kind"], category="alarme" if event["kind"] in codes.ALARMS else "autre", peer=peer,
                     transport=protect.TRANSPORT, verdict="ack", reason="", args=[], ms=round((time.perf_counter() - start) * 1000, 2), **event)
        return True

    async def tcp(self, reader, writer):
        peer = writer.get_extra_info("peername")[0]
        if not self.allowed(peer):
            self.refuse(peer, "TCP")
            writer.close()
            return
        if sum(self.connections.values()) >= MAX_TCP or self.connections[peer] >= MAX_TCP_PEER:
            writer.close()
            return
        if self.outside(peer) and sum(n for p, n in self.connections.items() if self.outside(p)) >= MAX_TCP_OUTSIDE:
            writer.close()
            return
        self.connections[peer] += 1
        bad = 0
        try:
            while bad < 5:
                raw = await asyncio.wait_for(reader.readuntil(dc09.CR), 60)
                start = raw.rfind(dc09.LF)
                reply = await self.handle(raw[max(start, 0):], peer, "TCP", raw)
                if reply:
                    writer.write(reply)
                    await asyncio.wait_for(writer.drain(), 10)
                    bad = 0
                else:
                    bad += self.mode != "silence"
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError, ConnectionError) as e:
            # Une trame sans CR final est une preuve à garder, même illisible.
            rest = getattr(e, "partial", b"")
            if isinstance(e, (asyncio.LimitOverrunError, asyncio.TimeoutError)):
                try:
                    rest = await asyncio.wait_for(reader.read(dc09.MAX_FRAME), 0.1)
                except (asyncio.TimeoutError, ConnectionError):
                    pass
            if rest.strip():
                await self.handle(rest, peer, "TCP")
        finally:
            self.connections[peer] -= 1
            if not self.connections[peer]:
                del self.connections[peer]
            writer.close()

    async def start(self, host, port):
        server = await asyncio.start_server(self.tcp, host, port, limit=dc09.MAX_FRAME)
        port = server.sockets[0].getsockname()[1]
        udp, _ = await asyncio.get_running_loop().create_datagram_endpoint(lambda: Udp(self), (host, port))
        return server, udp, port


class Udp(asyncio.DatagramProtocol):
    def __init__(self, receiver):
        self.receiver, self.tasks = receiver, set()

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        if not self.receiver.allowed(addr[0]):
            return self.receiver.refuse(addr[0], "UDP")
        if len(data) > dc09.MAX_FRAME or len(self.tasks) >= 64:
            return
        task = asyncio.ensure_future(self._answer(data, addr))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def _answer(self, data, addr):
        reply = await self.receiver.handle(data, addr[0], "UDP")
        if reply:
            self.transport.sendto(reply, addr)
