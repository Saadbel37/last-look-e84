import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
from threading import Lock
import time


HERE = Path(__file__).resolve().parent
SIM = HERE.parent / ".build" / ("room-sim.exe" if os.name == "nt" else "room-sim")
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/qr.js": ("qr.js", "text/javascript; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
COMMANDS = {
    "BOOK", "CHECKIN", "END", "CAPSENSE_DISMISS", "SIM_EVENT",
    "HW_PLUG_CAMERA", "PEER_DECLARE_LOST", "PEER_TICKET_CLAIMED",
}


class Bridge:
    def __init__(self, reader, writer, transport, port_name=None):
        self.reader = reader
        self.writer = writer
        self.transport = transport
        self.port_name = port_name
        self.clock = time.monotonic()
        self.lock = Lock()

    def _read_json_reply(self):
        # Skip occasional UART boot/debug lines before the controller's JSON frame.
        max_lines = 8 if self.transport == "uart" else 1
        for _ in range(max_lines):
            reply = self.reader.readline(1536)
            if not reply.endswith(b"\n"):
                raise OSError("No complete response from the room controller")
            stripped = reply.strip()
            if self.transport == "uart" and not stripped.startswith(b"{"):
                continue
            return json.loads(stripped)
        raise OSError("No valid JSON response from the room controller")

    def exchange(self, command):
        line = json.dumps(command, separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"
        if len(line) > 255:
            raise ValueError("Command exceeds the simulator line limit")
        self.writer.write(line)
        self.writer.flush()
        result = self._read_json_reply()
        if not isinstance(result, dict) or type(result.get("ok")) is not bool:
            raise OSError("Invalid response from the room controller")
        if result["ok"] and result.get("simulation") is not True:
            raise OSError("The controller did not identify itself as the demo firmware")
        return result

    def request(self, command=None):
        with self.lock:
            now = time.monotonic()
            elapsed = int(now - self.clock) if self.transport == "desktop" else 0
            if elapsed:
                status = self.exchange({"cmd": "TICK", "seconds": elapsed})
                if not status["ok"]:
                    raise OSError(f"Room controller rejected the clock update: {status['error']}")
                self.clock += elapsed
            else:
                status = None
            if command is not None:
                status = self.exchange(command)
                if status["ok"] and command["cmd"] == "BOOK":
                    self.clock = now
            elif status is None:
                status = self.exchange({"cmd": "STATUS"})
            status["transport"] = self.transport
            if self.port_name:
                status["serial_port"] = self.port_name
            return status


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def json_reply(self, status, value):
        self.reply(status, "application/json", json.dumps(value).encode("utf-8"))

    def error(self, status, code):
        self.json_reply(status, {"ok": False, "error": code})

    def local_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def controller_reply(self, command=None):
        try:
            result = self.server.bridge.request(command)
        except (OSError, ValueError) as error:
            self.log_error("Room controller: %s", error)
            self.error(502, "CONTROLLER_UNAVAILABLE")
            return
        self.json_reply(200 if result["ok"] else 409, result)

    def do_GET(self):
        if not self.local_host():
            return self.error(403, "LOCAL_ONLY")
        if self.path == "/api/status":
            return self.controller_reply()
        asset = ASSETS.get(self.path)
        if asset is None:
            return self.error(404, "NOT_FOUND")
        name, content_type = asset
        try:
            body = (HERE / name).read_bytes()
        except OSError as error:
            self.log_error("Dashboard asset: %s", error)
            return self.error(500, "ASSET_UNAVAILABLE")
        self.reply(200, content_type, body)

    def do_POST(self):
        if not self.local_host() or self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
            return self.error(403, "LOCAL_ORIGIN_REQUIRED")
        if self.path != "/api/command":
            return self.error(404, "NOT_FOUND")
        if self.headers.get_content_type() != "application/json":
            return self.error(415, "EXPECTED_JSON")
        length = self.headers.get("Content-Length", "")
        if not length.isascii() or not length.isdecimal() or len(length) > 3 or not 1 <= int(length) <= 255:
            return self.error(400, "INVALID_LENGTH")
        try:
            command = json.loads(self.rfile.read(int(length)))
        except (ValueError, RecursionError):
            return self.error(400, "INVALID_JSON")
        if not isinstance(command, dict) or not isinstance(command.get("cmd"), str):
            return self.error(400, "EXPECTED_COMMAND")
        if command["cmd"] not in COMMANDS:
            return self.error(400, "UNKNOWN_COMMAND")
        self.controller_reply(command)

    def log_request(self, code="-", size="-"):
        if str(code).startswith(("4", "5")) and self.path != "/favicon.ico":
            super().log_request(code, size)


def serve(port, bridge):
    bridge.request()
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.bridge = bridge
        print(f"http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def _rank_port(info):
    text = f"{info.description or ''} {info.manufacturer or ''} {info.hwid or ''}".lower()
    if "kitprog3" in text or "infineon" in text or "cypress" in text:
        return 0
    if "uart" in text or "usb serial" in text or "cdc" in text:
        return 1
    return 2


def open_serial_port(spec):
    import serial
    from serial.tools import list_ports

    ports = sorted(list_ports.comports(), key=_rank_port)
    if spec.lower() != "auto":
        port = serial.Serial(spec, 115200, timeout=2, write_timeout=2)
        time.sleep(0.1)
        port.reset_input_buffer()
        return port, spec

    if not ports:
        raise OSError("No serial ports found. Connect the E84 KitProg3 USB cable or omit --serial for desktop mode.")

    last_error = None
    for info in ports:
        try:
            port = serial.Serial(info.device, 115200, timeout=1.2, write_timeout=1.2)
            time.sleep(0.12)
            port.reset_input_buffer()
            probe = Bridge(port, port, "uart", port_name=info.device)
            probe.request()
            port.timeout = 2
            port.write_timeout = 2
            return port, info.device
        except (OSError, ValueError) as error:
            last_error = f"{info.device} ({info.description}): {error}"
            try:
                port.close()
            except Exception:
                pass
    raise OSError(f"No Last Look E84 controller responded on any serial port ({last_error})")


def main():
    parser = argparse.ArgumentParser(description="Local Last Look E84 demo dashboard")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--serial",
        help="KitProg3 port for the E84 firmware, e.g. COM4 or 'auto' to auto-detect",
    )
    parser.add_argument("--list-ports", action="store_true", help="List available USB serial ports and exit")
    args = parser.parse_args()
    if args.list_ports:
        try:
            from serial.tools import list_ports
        except ImportError:
            parser.exit(1, "UART requires pyserial: python -m pip install -r webapp/requirements-uart.txt\n")
        found = sorted(list_ports.comports(), key=_rank_port)
        if not found:
            print("No serial ports detected.")
        for info in found:
            print(f"{info.device}\t{info.description}\t[{info.hwid}]")
        return
    if args.serial:
        try:
            import serial  # noqa: F401
        except ImportError:
            parser.exit(1, "UART requires pyserial: python -m pip install -r webapp/requirements-uart.txt\n")
        try:
            port, port_name = open_serial_port(args.serial)
        except OSError as error:
            parser.exit(1, f"UART connection failed: {error}\n")
        with port:
            print(f"Connected to Last Look E84 on {port_name} (115200 8N1)", flush=True)
            serve(args.port, Bridge(port, port, "uart", port_name=port_name))
    else:
        if not SIM.is_file():
            parser.exit(1, "Build the C simulator first: python firmware/build.py\n")
        with subprocess.Popen([SIM], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as simulator:
            try:
                serve(args.port, Bridge(simulator.stdout, simulator.stdin, "desktop"))
            finally:
                simulator.stdin.close()
                try:
                    simulator.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    simulator.terminate()


if __name__ == "__main__":
    main()
