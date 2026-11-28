import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "webapp"))
import bridge  # noqa: E402


class _FakeWriter:
    def __init__(self):
        self.written = []

    def write(self, data):
        self.written.append(data)

    def flush(self):
        pass


class BridgeSerialTests(unittest.TestCase):
    def test_serial_bridge_skips_boot_banners_and_tags_port(self):
        payload = json.dumps({
            "ok": True, "simulation": True, "state": "FREE", "hw_mode": "PRIVACY_STRICT",
            "hardware": {"on_board": True, "trng": True, "imu": True},
        }).encode("ascii") + b"\r\n"
        reader = io.BytesIO(
            b"*** Booting Zephyr OS build v4.5.0 ***\r\n"
            b"[00:00:00.012,000] <inf> last_look: ready\r\n"
            + payload
        )
        writer = _FakeWriter()
        link = bridge.Bridge(reader, writer, "uart", port_name="COM7")
        reply = link.request()
        self.assertTrue(reply["ok"])
        self.assertEqual(reply["transport"], "uart")
        self.assertEqual(reply["serial_port"], "COM7")
        self.assertTrue(reply["hardware"]["on_board"])
        self.assertEqual(writer.written, [b'{"cmd":"STATUS"}\n'])


class DashboardTests(unittest.TestCase):
    def test_booking_checkout_and_next_group_handoff(self):
        with subprocess.Popen(
            [sys.executable, "-B", ROOT / "webapp" / "bridge.py", "--port", "0"],
            stdout=subprocess.PIPE, text=True, cwd=ROOT,
        ) as server:
            try:
                address = server.stdout.readline().strip()
                self.assertRegex(address, r"^http://127\.0\.0\.1:\d+$")
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(
                        channel=os.getenv("E84_BROWSER_CHANNEL", "msedge" if os.name == "nt" else "chromium"),
                        headless=os.getenv("E84_BROWSER_HEADLESS", "0" if os.name == "nt" else "1") != "0",
                    )
                    page = browser.new_page(viewport={"width": 390, "height": 844})
                    page.set_default_timeout(5000)
                    page.goto(address)
                    page.get_by_label("Booking duration").fill("100")
                    expect(page.locator("#checkin-preview")).to_contain_text("5 min")
                    expect(page.locator("#checkin-preview")).to_contain_text("5 sec")
                    page.get_by_label("Booking duration").fill("120")
                    page.get_by_role("button", name="Book room").click()
                    expect(page.locator("#room-state")).to_have_text("Waiting for check-in")
                    expect(page.locator("#timer")).to_have_text(re.compile(r"^00:0[4-6]$"))
                    expect(page.locator("#qr-panel")).to_be_visible()
                    token = page.locator("#qr-code").inner_text().replace(" ", "")
                    self.assertRegex(token, r"^\d{6}$")
                    page.locator("#qr-token").fill("000000")
                    page.get_by_role("button", name="Confirm with QR").click()
                    expect(page.locator("#error")).to_contain_text("Invalid")
                    page.locator("#qr-token").fill(token)
                    page.get_by_role("button", name="Confirm with QR").click()
                    expect(page.locator("#room-state")).to_have_text("In use")
                    expect(page.locator("#release-note")).to_contain_text("QR code")
                    page.get_by_role("button", name="Leave charger behind").click()
                    expect(page.locator("#room-state")).to_have_text("Room free")
                    expect(page.locator("#desk-note")).to_contain_text("Check desk")
                    self.assertEqual(page.locator("#grid .changed").count(), 2)

                    page.get_by_role("button", name="Book room").click()
                    page.get_by_role("button", name="Check in (CAPSENSE)").click()
                    expect(page.locator("#release-note")).to_contain_text("CAPSENSE")
                    page.get_by_role("button", name="Report found item").click()
                    expect(page.locator("#ticket")).to_contain_text("#0001")
                    expect(page.locator("#ticket")).to_contain_text("Booking 1")
                    expect(page.locator("#hw-uptime")).to_contain_text("Desktop simulator")
                    expect(page.locator("#chip-privacy")).to_contain_text("Mic OFF")
                    expect(page.locator("#chip-trng")).to_contain_text("TRNG")
                    page.locator(".raw-frame summary").click()
                    expect(page.locator("#raw-json")).to_contain_text('"hardware"')
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                    browser.close()
            finally:
                server.terminate()
                server.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
