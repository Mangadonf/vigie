"""Lancement : python -m vigie [config.json], ou python -m vigie reset-admin [config.json]."""
import asyncio
import json
import logging
import signal
import sys

from aiohttp import web

from .auth import Auth
from .natpmp import Opening
from .server import Receiver
from .store import Store
from .web import Site

log = logging.getLogger("vigie")


async def main(config):
    store = Store(config["database"])
    receiver, auth = Receiver(config, store), Auth(store)
    if not receiver.allow:
        log.warning("the \"allow\" list is empty: every panel will be refused")
    if config.get("internet_port"):
        receiver.opening = Opening(config["internet_port"], config["port"])
    server, udp, port = await receiver.start(config["listen"], config["port"])
    receiver.port = port
    runner = web.AppRunner(Site(config["web"], receiver, auth).app, access_log=None, shutdown_timeout=2)
    await runner.setup()
    await web.TCPSite(runner, config["web"]["listen"], config["web"]["port"]).start()
    log.info("DC-09 receiver on port %d (TCP and UDP), web interface on %s:%d", port, config["web"]["listen"], config["web"]["port"])
    if auth.setup_code:
        log.info("setup code to enter in the web interface: %s", auth.setup_code)
    stop = asyncio.Event()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stop.set)
    task = asyncio.ensure_future(receiver.opening.run()) if receiver.opening else None
    await stop.wait()
    if task:
        task.cancel()
        await asyncio.wait_for(receiver.opening.close(), 8)
    await runner.cleanup()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    args = sys.argv[1:]
    reset = args[:1] == ["reset-admin"]
    path = (args[1:] if reset else args) or ["config.json"]
    with open(path[0]) as f:
        settings = json.load(f)
    if reset:
        Store(settings["database"]).delete("admin")
        print("Account deleted. Restart Vigie to get a new setup code.")
    else:
        asyncio.run(main(settings))
