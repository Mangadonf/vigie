"""Webhooks d'UniFi Protect : détections des caméras, capteurs, sonnette et pannes, à part du DC-09."""
import json
import re

from . import codes

TRANSPORT = "Webhook"
# Ordre d'affichage. Les noms sont dans i18n, clé k.<signal>.
KINDS = ("personne", "visage", "vehicule", "plaque", "animal", "colis", "mouvement", "zone", "son", "sonnette", "ouverture", "fermeture",
         "passage", "fuite", "incendie", "monoxyde", "bris", "mesure", "sabotage", "panique", "armement", "desarmement", "batterie", "panne")
# Ubiquiti ne publie pas la liste des clés. Elles sont comparées en minuscules et sans ponctuation, d'abord en entier.
EXACT = {"armed": "armement", "arm": "armement", "arming": "armement", "co": "monoxyde", "coalarm": "monoxyde", "alarmco": "monoxyde",
         "ring": "sonnette", "doorbell": "sonnette", "doorbellring": "sonnette", "test": "test", "breach": "intrusion", "breached": "intrusion",
         "pet": "animal", "sensoralarm": "incendie", "audioalarm": "incendie", "audioalarmdetected": "incendie", "car": "vehicule",
         "offline": "panne", "device": "panne", "sos": "panique"}
# Puis par morceau, dans cet ordre : « sensorSmokeBatteryLow » est une pile, pas un incendie.
PARTS = (
    ("batterie", ("battery",)), ("test", ("smoketest",)),
    ("panne", ("fault", "endoflife", "cleaning", "fail", "issue", "offline", "disconnect", "ejected", "incompatible", "limit", "powercycl", "poorconnection")),
    ("fuite", ("leak",)), ("bris", ("glassbreak",)), ("incendie", ("smoke",)), ("monoxyde", ("cmonx", "carbonmonoxide", "monoxide")),
    ("intrusion", ("burglar",)), ("sabotage", ("tamper",)), ("panique", ("panic", "emergency")), ("desarmement", ("disarm",)),
    ("console", ("geofence", "admin", "setting", "recording", "update", "updating", "adopt", "discover", "rollback", "revert", "drive", "schedule", "userarrived", "userleft")),
    ("sirene", ("siren",)), ("son", ("babycry", "bark", "speak", "carhorn", "sound", "audio")),
    ("plaque", ("plate",)), ("visage", ("face", "personofinterest", "knownperson")), ("vehicule", ("vehicle",)),
    ("zone", ("line", "loiter", "idle")), ("personne", ("person", "ppe")), ("animal", ("animal",)), ("colis", ("package",)),
    ("ouverture", ("open",)), ("fermeture", ("close",)), ("passage", ("dooraccess", "nfc", "fingerprint", "scan")),
    ("mesure", ("extreme", "vape", "airquality", "temperature", "humidity")), ("mouvement", ("motion",)),
)
SPECIFIC = ("plaque", "visage", "zone")  # plus précis que « véhicule » ou « personne » quand les deux arrivent ensemble


def classify(key):
    key = re.sub(r"[^a-z0-9]", "", key.lower())
    return EXACT.get(key) or next((kind for kind, parts in PARTS if any(p in key for p in parts)), "autre")


def read(body):
    """Rend l'événement à journaliser. Lève ValueError si le contenu n'est pas celui de Protect."""
    data = json.loads(body)
    alarm = data.get("alarm") if isinstance(data, dict) else None
    if not isinstance(alarm, dict):
        raise ValueError("not a Protect webhook")
    name = str(alarm.get("name") or "")[:80]
    found = [(str(t["key"])[:60], str(t.get("device") or "")[:40]) for t in (alarm.get("triggers") or [])[:20] if isinstance(t, dict) and t.get("key")]
    if not found:
        found = [(str(c["condition"]["source"])[:60], "") for c in (alarm.get("conditions") or [])[:20]
                 if isinstance(c, dict) and isinstance(c.get("condition"), dict) and c["condition"].get("source")]
    kinds = list(dict.fromkeys(classify(key) for key, _ in found)) or ["autre"]
    kind = next((k for k in kinds if k in codes.ALARMS), None) or next((k for k in kinds if k in SPECIFIC), kinds[0])
    # Une vignette éventuelle n'est pas gardée : le journal reste petit et sans image.
    kept = {"alarm": {k: alarm[k] for k in ("name", "sources", "conditions", "triggers") if k in alarm}, "timestamp": data.get("timestamp")}
    return {"kind": kind, "kinds": kinds, "raw": json.dumps(kept, ensure_ascii=False, separators=(",", ":"))[:4000],
            "events": [{"code": key, "zone": device, "text": name, "qualifier": "", "group": ""} for key, device in dict.fromkeys(found)]}


KEYS = {"personne": "person", "visage": "face_unknown", "vehicule": "vehicle", "plaque": "license_plate_unknown", "animal": "animal",
        "colis": "package", "mouvement": "motion", "zone": "line_crossing", "son": "alrmBark", "sonnette": "ring", "ouverture": "sensorOpened",
        "fermeture": "sensorClosed", "passage": "nfcCardScanned", "fuite": "sensorWaterLeak", "incendie": "alrmSmoke", "monoxyde": "alrmCmonx",
        "bris": "alrmGlassBreak", "mesure": "sensorExtremeValues", "sabotage": "sensorTamper", "panique": "panic", "armement": "armed",
        "desarmement": "disarmed", "batterie": "sensorBatteryLow", "panne": "deviceDisconnected"}


def sample(kind, name, now):
    """Webhook d'essai, de la même forme que ceux de Protect."""
    key, device = KEYS[kind], "0123456789AB"
    return json.dumps({"alarm": {"name": name, "sources": [{"device": device, "type": "include"}],
                                 "conditions": [{"condition": {"type": "is", "source": key}}],
                                 "triggers": [{"key": key, "device": device}]}, "timestamp": int(now * 1000)})
