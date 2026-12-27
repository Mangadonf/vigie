# Vigie

[Français](README.fr.md)

A small self-hosted SIA DC-09 monitoring station, to see what an alarm really sends and compare it with the standard. It was written to test UniFi Protect alarms, and accepts any panel that sends `SIA-DCS` or `ADM-CID` over DC-09.

![Home page with an alarm in progress](docs/home.jpg)

- **Receiver** over TCP and UDP, unencrypted or AES 128, 192 and 256.
- **Web interface** with alarm state, live log, tests and a conformity report, on phone and desktop.
- **Eight languages**: English, French, Spanish, Portuguese, German, Italian, Simplified Chinese and Arabic.
- **Failure tests**: Vigie can refuse, stay silent or reply late, to see how your alarm reacts.
- **Built-in manual** in every language: what Vigie is for, how to connect an alarm, how to read a frame, what to do when something goes wrong.
- **Simulator** to try everything without an alarm. Its frames are left out of the report.

> Vigie is a test tool. It calls nobody and does not replace a professional monitoring service.

| Log | Manual | Phone |
| --- | --- | --- |
| ![Log with a decoded frame](docs/log.jpg) | ![Built-in manual](docs/manual.jpg) | <img src="docs/phone.jpg" alt="Phone, dark mode" width="220"> |

## Install with Docker

```bash
git clone https://github.com/Mangadonf/vigie.git && cd vigie
```

```bash
cp config.example.json config.json
```

Edit `config.json` (see [Settings](#settings)), then:

```bash
docker compose up -d --build
```

```bash
docker logs vigie
```

The log shows the setup code asked for on first access. You also need an authenticator app.

The interface listens on `127.0.0.1:8391` over HTTP. Put an HTTPS reverse proxy in front of it: without HTTPS, browsers refuse the session cookie, except on `localhost`.

`compose.yaml` uses the host network, which needs Linux. `config.json` must be readable by user 10001 of the container.

### On a Synology NAS

1. Copy the project to a shared folder such as `docker/vigie`, with your `config.json`.
2. In Container Manager, create a project from that folder. The setup code is in the container's log.
3. In Control Panel, Login Portal, Advanced, Reverse Proxy, send `https://*:8392` to `http://127.0.0.1:8391`.
4. In Security, Certificate, Settings, give `*:8392` a valid certificate.
5. Add the name you type in the browser to `web.hosts`.

To update, replace the files, stop the project, raise the `image` version in its YAML configuration (for example `vigie:1.7`), save, and choose to create and start it. Without a new version, Container Manager keeps the old image.

## First use

1. Open the interface, enter the setup code, choose a password and scan the QR code with an authenticator app.
2. In **Tests**, send a simulated frame. It appears in **Log**.
3. In UniFi Protect, open Integrations, then the alarm response, and choose the custom SIA DC-09 option. Menu names may change with the version. Enter the address of the server, port `3910`, the account number from `config.json` (`1234` in the example), the encryption key if there is one, and `L0` as line prefix.
4. Trigger a real event. **Home** colours each signal your alarm has sent, **Log** shows the decoded frame, and **Standard** lists the gaps with DC-09.
5. In **Tests**, choose a failure such as silence, trigger the alarm again and see in **Standard** how many times it retries.

The **Manual** page explains each screen, the parts of a frame and the usual problems.

## Settings

| Key | Meaning |
| --- | --- |
| `port` | DC-09 port, TCP and UDP. 3910 is the UniFi Protect default |
| `allow` | Addresses or networks that may send frames. `0.0.0.0/0` accepts all of them |
| `internet_port` | Optional. Port that Vigie opens on your router, in TCP and UDP. See [below](#receive-frames-from-the-internet) |
| `window_past`, `window_future` | Accepted clock offset for encrypted frames, in seconds |
| `web.hosts` | Names accepted in the browser's address bar |
| `web.proxies` | Reverse proxies trusted to give the visitor's address |
| `accounts` | One entry per account number (3 to 16 hexadecimal digits) |
| `accounts.*.key` | AES key of 32, 48 or 64 hexadecimal digits, `"auto"` to let Vigie create one and show it on the Security page, or `null` |
| `accounts.*.require_encryption` | `true` ignores unencrypted frames |

### Receive frames from the Internet

Set `"internet_port": 43910`, `"key": "auto"` for the account, and `"0.0.0.0/0"` in `allow`. Vigie asks the router to open that port in TCP and UDP, always the same one, renews it every 30 minutes and closes it when it stops. The router must offer NAT-PMP, which usually comes with UPnP: on UniFi, both are in the Internet settings.

Through this port, only encrypted frames of a known account get a reply. Your local network can still send unencrypted ones.

After 20 unanswered frames within a minute, an Internet address is no longer read until that minute ends. Vigie keeps at most 2,000 of these frames a day, cut to 512 bytes, to protect the disk.

If you open the port yourself instead, set a key and `require_encryption`. Without them, anyone who guesses the account number can send false alarms. Never expose the web interface: use a VPN.

An alarm with cellular backup sends its frames from the Internet when it fails over. A receiver behind the connection that just went down cannot get them: to test that case, host Vigie somewhere else.

### Receive UniFi Protect events

Ubiquiti does not publish which events Protect sends over DC-09. For everything else (people, vehicles, animals, packages, doorbell, sounds, sensors, faults), Vigie also accepts Protect webhooks. They are logged and counted apart, and never enter the conformity report.

In Protect, create an automation, choose the Webhook action, then “Custom Webhook”: address `https://<vigie>/api/protect`, method POST, Bearer authentication with the token shown on the Security page. Keep the default content. The name in the address must be listed in `web.hosts`.

The trigger names come from community sources, because Ubiquiti does not publish them. An unknown trigger is logged as “Other signal” with its original name. Thumbnails are never stored.

## Run without Docker

Python 3.10 or later is required.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m vigie config.json
```

Tests: `.venv/bin/python -m unittest`

## Lost password

```bash
docker exec vigie python -m vigie reset-admin config.json
```

Restart the container: a new setup code appears in its log. The log entries are kept. Without Docker, run `.venv/bin/python -m vigie reset-admin config.json`, then restart.

## Replies

| Situation | Reply |
| --- | --- |
| Valid frame | `ACK`, encrypted if the frame was, timestamped if it was |
| Encrypted frame outside the time window (-40 s, +20 s) | `NAK` with the server time |
| Unencrypted frame outside the window | `ACK`, gap noted in the report |
| Unsupported format or unreadable event | `DUH` |
| Unknown account, or encryption required but missing | none |
| Wrong CRC, length or structure, decryption impossible, encrypted frame without a valid time | none |

The event is saved before the `ACK` is sent, with the exact bytes received. Entries are chained with SHA-256.

## What the conformity report relies on

- **Main reference: the [open source library published with SIA](https://github.com/Swissdotnet/sia-dc-09-library)**. It is used for the form of the replies, the time window, silence for unknown accounts and data content. None of its code is reused.
- **The 2021 edition of the standard, read only in part**: CRC, length, sequence, account, encryption.
- **Published real frames**: one from UniFi and one example from the standard.

Vigie has not been verified against the complete official text, and the 2026 edition has not been read. That edition adds automatic commissioning and key rotation. The library accepts sequence number 0000; the text gives 0001 to 9999, and Vigie follows the text.

Not done yet: `RSP` replies, remote commands, link supervision. Vigie is not certified and is not affiliated with SIA or Ubiquiti.

## Security

Argon2id password and one-time code, lockout after five failures, address list, limits per address, dependencies checked by hash, strict content policy with no external resource, unprivileged read-only container.

Found a vulnerability? Report it privately from the repository's Security tab, not in a public issue.

## Contribute

Texts live in `vigie/static/i18n`, one JSON file per language, and the manual in `vigie/static/manual`, one text file per language. To add a language, copy `en.json` and `en.txt`, translate them and add the language to `LANGS` in `vigie/static/app.js`; the tests check that nothing is missing. Translations other than French and English have not been reviewed by native speakers, so corrections are welcome. Code comments are in French.

## License

[MIT](LICENSE)
