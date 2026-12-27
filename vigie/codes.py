"""Regroupe les codes SIA et Contact ID en signaux."""

# Ordre d'affichage des signaux attendus. Les noms sont dans i18n, clé k.<signal>.
KINDS = ("intrusion", "fin", "armement", "desarmement", "sabotage", "batterie", "test", "panique", "incendie", "fuite", "monoxyde", "panne")
ALARMS = {"intrusion", "sabotage", "panique", "incendie", "medical", "fuite", "monoxyde", "bris", "indefinie"}
SIA = {
    "BA": "intrusion", "BV": "intrusion", "BR": "fin", "BH": "fin", "BC": "fin",
    "CL": "armement", "CA": "armement", "CG": "armement", "CF": "armement", "CP": "armement", "CQ": "armement",
    "OP": "desarmement", "OA": "desarmement", "OG": "desarmement", "OQ": "desarmement", "OR": "desarmement",
    "TA": "sabotage", "TR": "retablissement", "YT": "batterie", "XT": "batterie", "YR": "retablissement", "XR": "retablissement",
    "RP": "test", "RX": "test", "TX": "test", "PA": "panique", "HA": "panique", "PR": "retablissement", "HR": "retablissement",
    "FA": "incendie", "FR": "retablissement", "KA": "incendie", "KR": "retablissement",
    "WA": "fuite", "WR": "retablissement", "GA": "monoxyde", "GR": "retablissement", "UA": "indefinie", "UR": "retablissement",
    "ZA": "mesure", "ZR": "retablissement", "TS": "test", "TE": "test",
    "AT": "panne", "AR": "retablissement", "YC": "panne", "YK": "retablissement", "YP": "panne", "YQ": "retablissement",
    "BT": "panne", "BJ": "retablissement", "FT": "panne", "FJ": "retablissement", "UT": "panne", "UJ": "retablissement",
    "ET": "panne", "ER": "retablissement", "LT": "panne", "LR": "retablissement", "MA": "medical", "QA": "medical", "MR": "retablissement", "QR": "retablissement",
}


def classify(token, code, qualifier=""):
    if token == "NULL":
        return "liaison"
    if token == "SIA-DCS":
        return SIA.get(code, "autre")
    if not code.isdigit():
        return "autre"
    n = int(code)
    if 400 <= n <= 459:  # en Contact ID, 1 = mise hors service et 3 = mise en service
        return "armement" if qualifier == "3" else "desarmement"
    if n in (601, 602, 603, 608):
        return "test"
    if qualifier == "3":
        return "fin" if 130 <= n <= 139 and n != 137 else "retablissement"
    if n in (137, 144, 145, 383):
        return "sabotage"
    if n in (302, 311, 338, 384):
        return "batterie"
    if n in (151, 157, 162):
        return "monoxyde"
    if n == 154:
        return "fuite"
    if n in (140, 150):
        return "indefinie"
    if n in (152, 153, 158, 159, 161, 163, 168, 169):
        return "mesure"
    if n == 146:
        return "intrusion"
    for low, high, kind in ((100, 102, "medical"), (110, 118, "incendie"), (120, 126, "panique"), (130, 139, "intrusion"),
                            (141, 143, "panne"), (147, 147, "panne"), (300, 399, "panne")):
        if low <= n <= high:
            return kind
    return "autre"
