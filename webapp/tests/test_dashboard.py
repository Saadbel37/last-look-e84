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


class QrEncoderTests(unittest.TestCase):
    def test_iso18004_qr_roundtrip_and_reed_solomon(self):
        script = r"""
const qr = require(process.argv[1]);
for (const payload of ["LASTLOOK:2B:482910", "LASTLOOK:2B:000001", "Hello, world!"]) {
  const res = qr.encode(payload);
  const m = res.modules, s = res.size;
  const f1 = [m[8][0],m[8][1],m[8][2],m[8][3],m[8][4],m[8][5],m[8][7],m[8][8],m[7][8],m[5][8],m[4][8],m[3][8],m[2][8],m[1][8],m[0][8]];
  const f2 = [m[s-1][8],m[s-2][8],m[s-3][8],m[s-4][8],m[s-5][8],m[s-6][8],m[s-7][8],m[8][s-8],m[8][s-7],m[8][s-6],m[8][s-5],m[8][s-4],m[8][s-3],m[8][s-2],m[8][s-1]];
  if (f1.join("") !== f2.join("")) throw new Error("Format copies mismatch");
  const raw = parseInt(f1.join(""), 2) ^ 0x5412;
  let rem = raw;
  for (let i = 14; i >= 10; i--) if ((rem >>> i) & 1) rem ^= 0x537 << (i - 10);
  if (rem !== 0 || (raw >>> 13) !== 0 || ((raw >>> 10) & 7) !== res.mask || m[s-8][8] !== 1) {
    throw new Error("Invalid format/dark module");
  }
  const func = Array.from({length:s}, () => new Uint8Array(s));
  const markF = (t,l) => { for(let dr=-1;dr<=7;dr++) for(let dc=-1;dc<=7;dc++) if(t+dr>=0&&t+dr<s&&l+dc>=0&&l+dc<s) func[t+dr][l+dc]=1; };
  markF(0,0); markF(0,s-7); markF(s-7,0);
  for(let i=0;i<s;i++) { func[6][i]=1; func[i][6]=1; }
  const align = [null, [], [6,18], [6,22], [6,26]][res.version];
  for (const cr of align) for (const cc of align) if (!func[cr][cc]) for(let dr=-2;dr<=2;dr++) for(let dc=-2;dc<=2;dc++) func[cr+dr][cc+dc]=1;
  for(let i=0;i<=8;i++) { func[8][i]=1; func[i][8]=1; }
  for(let i=0;i<8;i++) { func[8][s-1-i]=1; func[s-1-i][8]=1; }
  const mbit = (k,r,c) => [((r+c)%2)==0, (r%2)==0, (c%3)==0, ((r+c)%3)==0, ((Math.floor(r/2)+Math.floor(c/3))%2)==0, (((r*c)%2)+((r*c)%3))==0, ((((r*c)%2)+((r*c)%3))%2)==0, ((((r+c)%2)+((r*c)%3))%2)==0][k];
  const bits = [];
  let up = true;
  for (let right = s - 1; right >= 1; right -= 2) {
    if (right === 6) right = 5;
    for (let step = 0; step < s; step++) {
      const r = up ? s - 1 - step : step;
      for (let dx = 0; dx < 2; dx++) {
        const c = right - dx;
        if (!func[r][c]) bits.push(m[r][c] ^ (mbit(res.mask, r, c) ? 1 : 0));
      }
    }
    up = !up;
  }
  const cws = [];
  for (let i = 0; i + 8 <= bits.length; i += 8) {
    let b = 0;
    for (let j = 0; j < 8; j++) b = (b << 1) | bits[i + j];
    cws.push(b);
  }
  const exp = new Uint8Array(512), log = new Uint8Array(256);
  for (let i=0,x=1; i<255; i++) { exp[i]=x; log[x]=i; x<<=1; if(x&256) x^=0x11d; }
  for (let i=255; i<512; i++) exp[i]=exp[i-255];
  const gmul = (a,b) => (a===0||b===0)?0:exp[log[a]+log[b]];
  const specs = [null, [16,10,1], [28,16,1], [44,26,1], [64,18,2]];
  const [dataBytes, ecPer, blocks] = specs[res.version];
  const bSize = dataBytes / blocks;
  const decodedBytes = [];
  for (let b = 0; b < blocks; b++) {
    const blk = [];
    for (let i = 0; i < bSize; i++) blk.push(cws[i * blocks + b]);
    for (let i = 0; i < ecPer; i++) blk.push(cws[dataBytes + i * blocks + b]);
    for (let sIdx = 0; sIdx < ecPer; sIdx++) {
      let syn = 0;
      for (const byte of blk) syn = gmul(syn, exp[sIdx]) ^ byte;
      if (syn !== 0) throw new Error("Non-zero RS syndrome");
    }
    decodedBytes.push(...blk.slice(0, bSize));
  }
  const dbits = decodedBytes.flatMap(b => Array.from({length:8}, (_,i) => (b>>>(7-i))&1));
  const len = parseInt(dbits.slice(4,12).join(""), 2);
  const out = [];
  for (let i = 0; i < len; i++) out.push(parseInt(dbits.slice(12+i*8, 20+i*8).join(""), 2));
  if (Buffer.from(out).toString("utf8") !== payload) throw new Error("Payload mismatch");
}
"""
        subprocess.run(["node", "-e", script, str(ROOT / "webapp" / "qr.js")], check=True, timeout=10)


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
                    expect(page.locator("#kiosk-screen")).to_have_attribute("data-view", "free")
                    page.get_by_label("Booking duration").fill("100")
                    expect(page.locator("#checkin-preview")).to_contain_text("5 min")
                    expect(page.locator("#checkin-preview")).to_contain_text("5 sec")
                    page.get_by_label("Booking duration").fill("120")
                    page.get_by_role("button", name="Book room").click()
                    expect(page.locator("#room-state")).to_have_text("Waiting for check-in")
                    expect(page.locator("#kiosk-screen")).to_have_attribute("data-view", "wait")
                    expect(page.locator("#kiosk-qr-svg")).to_have_attribute("viewBox", "0 0 33 33")
                    expect(page.locator("#timer")).to_have_text(re.compile(r"^00:0[4-6]$"))
                    expect(page.locator("#qr-panel")).to_be_visible()
                    token = page.locator("#qr-code").inner_text().replace(" ", "")
                    self.assertRegex(token, r"^\d{6}$")
                    expect(page.locator("#kiosk-qr-payload")).to_have_text(f"LASTLOOK:2B:{token}")
                    page.locator("#qr-token").fill("000000")
                    page.get_by_role("button", name="Confirm with QR").click()
                    expect(page.locator("#error")).to_contain_text("Invalid")
                    page.locator("#qr-token").fill(token)
                    page.get_by_role("button", name="Confirm with QR").click()
                    expect(page.locator("#room-state")).to_have_text("In use")
                    expect(page.locator("#kiosk-screen")).to_have_attribute("data-view", "active")
                    expect(page.locator("#release-note")).to_contain_text("QR code")
                    page.get_by_role("button", name="Leave charger behind").click()
                    expect(page.locator("#room-state")).to_have_text("Room free")
                    expect(page.locator("#kiosk-screen")).to_have_attribute("data-view", "alert")
                    self.assertEqual(page.locator("#kiosk-desk-grid .k-laptop").count(), 6)
                    self.assertEqual(page.locator("#kiosk-desk-grid .k-item").count(), 2)
                    expect(page.locator("#desk-note")).to_contain_text("Check desk")
                    self.assertEqual(page.locator("#grid .changed").count(), 2)

                    # Verify driving the full cycle directly from the 4.3-inch touchscreen kiosk buttons
                    page.locator("#kiosk-dismiss").click()
                    expect(page.locator("#kiosk-screen")).to_have_attribute("data-view", "free")
                    page.locator("#kiosk-book-120").click()
                    expect(page.locator("#kiosk-screen")).to_have_attribute("data-view", "wait")
                    page.locator("#kiosk-sim-qr-scan").click()
                    expect(page.locator("#kiosk-screen")).to_have_attribute("data-view", "active")
                    expect(page.locator("#kiosk-active-method")).to_contain_text("QR code")
                    page.locator("#kiosk-report-found").click()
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
