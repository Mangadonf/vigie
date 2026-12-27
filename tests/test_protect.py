import unittest

from vigie import protect


class Keys(unittest.TestCase):
    def test_known_spellings(self):
        for key, kind in {
            "person": "personne", "face_unknown": "visage", "license_plate_known": "plaque", "vehicle": "vehicule", "animal": "animal", "package": "colis",
            "motion": "mouvement", "line_crossing": "zone", "smartDetectLoiterZone": "zone", "ring": "sonnette", "alrmSmoke": "incendie", "alrmCmonx": "monoxyde",
            "alrmBurglar": "intrusion", "alrmBark": "son", "alrmBabyCry": "son", "alrmSiren": "sirene", "alrmGlassBreak": "bris", "sensorWaterLeak": "fuite",
            "sensorOpened": "ouverture", "sensorClosed": "fermeture", "sensorMotion": "mouvement", "sensorBatteryLow": "batterie", "sensorSmokeBatteryLow": "batterie",
            "sensorSmokeTest": "test", "sensorSmokeFault": "panne", "sensorSmokeEndOfLife": "panne", "sensorTamper": "sabotage", "sensorExtremeValues": "mesure",
            "sensorVape": "mesure", "alarmHubEntryOpened": "ouverture", "alarmHubGlassBreak": "bris", "alarmHubBatteryLow": "batterie", "deviceDisconnected": "panne",
            "driveFailed": "panne", "recordingDeleted": "console", "userArrived": "console", "nfcCardScanned": "passage", "armed": "armement", "Disarmed": "desarmement",
            "Water Leak": "fuite", "Door Opened": "ouverture", "Settings Changed": "console", "jamaisVu": "autre"}.items():
            self.assertEqual(protect.classify(key), kind, key)
