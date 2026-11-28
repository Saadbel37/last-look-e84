import json
import os
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / ".build" / ("room-sim.exe" if os.name == "nt" else "room-sim")


def exchange(*commands):
    result = subprocess.run(
        [SIM], input="".join(json.dumps(command) + "\n" for command in commands),
        capture_output=True, text=True, check=True, timeout=5,
    )
    return [json.loads(line) for line in result.stdout.splitlines()]


class SimulatorTests(unittest.TestCase):
    def test_short_reservation_releases_at_check_in_deadline(self):
        booked, waiting, released = exchange(
            {"cmd": "BOOK", "duration_min": 30, "demo_scale": True},
            {"cmd": "TICK", "seconds": 1},
            {"cmd": "TICK", "seconds": 1},
        )
        self.assertEqual(booked["state"], "RESERVED_WAITING")
        self.assertEqual(booked["grace_total_sec"], 2)
        self.assertEqual(waiting["grace_remaining_sec"], 1)
        self.assertEqual(released["state"], "FREE")
        self.assertEqual(released["last_release"], "NO_SHOW")

    def test_check_in_windows_and_early_release(self):
        for duration, grace in ((1, 3), (30, 90), (45, 135), (60, 180), (100, 300), (120, 360)):
            with self.subTest(duration=duration):
                booked, _, checked_in, _, ended, late = exchange(
                    {"cmd": "BOOK", "duration_min": duration},
                    {"cmd": "TICK", "seconds": grace - 1},
                    {"cmd": "CHECKIN"},
                    {"cmd": "TICK", "seconds": 2},
                    {"cmd": "END"},
                    {"cmd": "CHECKIN"},
                )
                self.assertEqual(booked["grace_total_sec"], grace)
                self.assertEqual(checked_in["state"], "ACTIVE")
                self.assertEqual(checked_in["booking_remaining_sec"], duration * 60 - grace + 1)
                self.assertEqual(ended["state"], "FREE")
                self.assertEqual(ended["last_release"], "EARLY_FINISH")
                self.assertFalse(late["ok"])

    def test_desk_checkout_distinguishes_new_height_movement_and_missing_data(self):
        cases = (
            ("EARLY_LEAVE", "CLEAR", []),
            ("LEAVE_WITH_ITEM", "POSSIBLE_ITEM", [[3, 4], [3, 5]]),
            ("NUDGED_LAPTOP", "UNCERTAIN_CHANGE", [[1, 1], [1, 3], [2, 1], [2, 3]]),
            ("SENSOR_DROPOUT", "SENSOR_UNCERTAIN", []),
        )
        for event, status, zones in cases:
            with self.subTest(event=event):
                _, _, ended, dismissed = exchange(
                    {"cmd": "BOOK", "duration_min": 30},
                    {"cmd": "CHECKIN"},
                    {"cmd": "SIM_EVENT", "type": event},
                    {"cmd": "CAPSENSE_DISMISS"},
                )
                self.assertEqual(ended.get("state"), "FREE", ended)
                self.assertEqual(ended["diff_status"], status)
                self.assertEqual(ended["changed_zones"], zones)
                if status != "CLEAR":
                    self.assertEqual(dismissed["diff_status"], "ACKNOWLEDGED")

    def test_virtual_camera_requires_module_and_confirmed_empty_room(self):
        boot, _, _, unsupported, manual, with_camera, _, _, ignored_reboot, found = exchange(
            {"cmd": "STATUS"},
            {"cmd": "BOOK", "duration_min": 30},
            {"cmd": "CHECKIN"},
            {"cmd": "SIM_EVENT", "type": "FLOOR_BACKPACK"},
            {"cmd": "END"},
            {"cmd": "HW_PLUG_CAMERA", "connected": True},
            {"cmd": "BOOK", "duration_min": 30},
            {"cmd": "CHECKIN"},
            {"cmd": "HW_PLUG_CAMERA", "connected": False},
            {"cmd": "SIM_EVENT", "type": "FLOOR_BACKPACK"},
        )
        self.assertEqual(boot.get("hw_mode"), "PRIVACY_STRICT")
        self.assertFalse(unsupported["ok"])
        self.assertEqual(manual["state"], "FREE")
        self.assertEqual(with_camera["hw_mode"], "EMPTY_ROOM_AI")
        self.assertTrue(with_camera["simulation"])
        self.assertFalse(ignored_reboot["ok"])
        self.assertEqual((found["diff_status"], found["item_location"]), ("POSSIBLE_ITEM", "FLOOR"))
        self.assertFalse(found["privacy"]["cam_active"])

        *_, unverified = exchange(
            {"cmd": "HW_PLUG_CAMERA", "connected": True},
            {"cmd": "BOOK", "duration_min": 30, "demo_scale": True},
            {"cmd": "CHECKIN"},
            {"cmd": "TICK", "seconds": 30},
            {"cmd": "END"},
        )
        self.assertEqual(unverified["diff_status"], "SENSOR_UNCERTAIN")
        self.assertEqual(unverified["last_release"], "END_OF_SLOT")

    def test_next_group_links_floor_report_to_last_attended_slot_not_no_show(self):
        report = {"cmd": "PEER_DECLARE_LOST", "location": "FLOOR_UNDER_TABLE"}
        book = {"cmd": "BOOK", "duration_min": 30, "demo_scale": True}
        check_in = {"cmd": "CHECKIN"}
        _, _, no_previous, _, _, ghost, _, _, found, duplicate, wrong_code, closed = exchange(
            book, check_in, report, {"cmd": "END"},
            book, {"cmd": "TICK", "seconds": 5},
            book, check_in, report, report,
            {"cmd": "PEER_TICKET_CLAIMED", "ticket_id": 99},
            {"cmd": "PEER_TICKET_CLAIMED", "ticket_id": 1},
        )
        self.assertEqual(no_previous["error"], "NO_PREVIOUS_GROUP")
        self.assertEqual(ghost["last_release"], "NO_SHOW")
        self.assertEqual(
            found["peer_lost_ticket"],
            {"ticket_id": 1, "previous_slot": 1, "location": "FLOOR_UNDER_TABLE"},
        )
        self.assertFalse(duplicate["ok"])
        self.assertFalse(wrong_code["ok"])
        self.assertIsNone(closed["peer_lost_ticket"])

    def test_bad_line_keeps_following_request_intact(self):
        requests = b'{"cmd":"BOOK","duration_min":30}\x00\n{"cmd":"STATUS"}\n'
        output = subprocess.run([SIM], input=requests, capture_output=True, check=True, timeout=5)
        rejected, status = map(json.loads, output.stdout.splitlines())
        self.assertFalse(rejected["ok"])
        self.assertEqual(status["state"], "FREE")

    def test_picking_up_the_simulated_charger_clears_the_desk_notice(self):
        *_, before, after = exchange(
            {"cmd": "BOOK", "duration_min": 30},
            {"cmd": "CHECKIN"},
            {"cmd": "SIM_EVENT", "type": "LEAVE_WITH_ITEM"},
            {"cmd": "SIM_EVENT", "type": "ITEM_PICKED_UP"},
        )
        self.assertEqual(before["diff_status"], "POSSIBLE_ITEM")
        self.assertEqual(after.get("diff_status"), "CLEAR", after)
        self.assertEqual(after["changed_zones"], [])
        self.assertEqual(after["last_release"], "EARLY_FINISH")

    def test_qr_token_rotates_rejects_stale_and_confirms_checkin(self):
        booked, rotated = exchange(
            {"cmd": "BOOK", "duration_min": 120},
            {"cmd": "TICK", "seconds": 30},
        )
        first_token = booked["checkin_token"]
        second_token = rotated["checkin_token"]
        self.assertRegex(first_token, r"^\d{6}$")
        self.assertRegex(second_token, r"^\d{6}$")
        self.assertNotEqual(first_token, second_token)

        _, _, stale, wrong, bad_method, confirmed = exchange(
            {"cmd": "BOOK", "duration_min": 120},
            {"cmd": "TICK", "seconds": 30},
            {"cmd": "CHECKIN", "method": "QR_TOKEN", "token": first_token},
            {"cmd": "CHECKIN", "method": "QR_TOKEN", "token": "000000"},
            {"cmd": "CHECKIN", "method": "REMOTE"},
            {"cmd": "CHECKIN", "method": "QR_TOKEN", "token": second_token},
        )
        self.assertEqual(stale["error"], "INVALID_CHECKIN_TOKEN")
        self.assertEqual(wrong["error"], "INVALID_CHECKIN_TOKEN")
        self.assertEqual(bad_method["error"], "INVALID_CHECKIN_METHOD")
        self.assertEqual(confirmed["state"], "ACTIVE")
        self.assertEqual(confirmed["checkin_method"], "QR_TOKEN")
        self.assertIsNone(confirmed["checkin_token"])

    def test_capsense_and_ble_checkin_record_method_and_noshow_clears_token(self):
        _, capsense, _, _, ble, _, _, ghost = exchange(
            {"cmd": "BOOK", "duration_min": 60},
            {"cmd": "CHECKIN", "method": "CAPSENSE"},
            {"cmd": "END"},
            {"cmd": "BOOK", "duration_min": 60},
            {"cmd": "CHECKIN", "method": "BLE_PROXIMITY"},
            {"cmd": "END"},
            {"cmd": "BOOK", "duration_min": 30, "demo_scale": True},
            {"cmd": "TICK", "seconds": 2},
        )
        self.assertEqual(capsense["checkin_method"], "CAPSENSE")
        self.assertEqual(ble["checkin_method"], "BLE_PROXIMITY")
        self.assertEqual(ghost["last_release"], "NO_SHOW")
        self.assertIsNone(ghost["checkin_token"])

    def test_hardware_telemetry_and_crlf_serial_lines(self):
        requests = (
            b'{"cmd":"STATUS"}\r\n'
            b'{"cmd":"HW_PLUG_CAMERA","connected":true}\r\n'
            b'{"cmd":"STATUS"}\r\n'
        )
        output = subprocess.run([SIM], input=requests, capture_output=True, check=True, timeout=5)
        boot, plugged, after = map(json.loads, output.stdout.splitlines())
        for reply in (boot, plugged, after):
            hw = reply["hardware"]
            self.assertIs(hw["on_board"], False)
            for key in ("trng", "imu", "capsense", "tof", "watchdog"):
                self.assertIn(key, hw)
                self.assertIsInstance(hw[key], bool)
            for key in ("imu_mg", "imu_bumps", "uptime_sec"):
                self.assertIsInstance(hw[key], int)
        self.assertEqual(after["hw_mode"], "EMPTY_ROOM_AI")


if __name__ == "__main__":
    unittest.main()
