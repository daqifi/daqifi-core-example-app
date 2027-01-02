"""Check the live stream against a small simulated board, without a device.

Build the CLI, then run:
    python3 tests/live_stream.py bin/Debug/net10.0/Daqifi.Core.Cli.dll

The board answers only what the CLI asks. AI0 always reads 1 V, AI1 2 V and so on, so a value under
the name of another input is noticed.
"""

import csv
import json
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

TICKS_PER_SECOND = 50_000_000
COUNTS_PER_VOLT = 800  # 4,000 counts are 5 V


def varint(value):
    out = bytearray()
    while value > 127:
        out.append(value & 127 | 128)
        value >>= 7
    return bytes(out) + bytes([value])


def field(number, value):
    """A protobuf field: an int as a varint, bytes with their length in front."""
    if isinstance(value, int):
        return varint(number << 3) + varint(value)
    return varint(number << 3 | 2) + varint(len(value)) + value


def message(*fields):
    body = b"".join(fields)
    return varint(len(body)) + body


def floats(*values):
    return struct.pack(f"<{len(values)}f", *values)


# What a board says about itself: 16 analog inputs of 0 to 5 V, 16 digital lines, serial number 1.
STATUS = message(
    field(16, TICKS_PER_SECOND), field(17, 16), field(25, floats(*[5.0] * 16)),
    field(27, 5 * COUNTS_PER_VOLT), field(29, floats(*[1.0] * 16)),
    field(31, floats(*[1.0] * 16)), field(32, floats(*[0.0] * 16)),
    field(35, 16), field(66, b"Nq1"), field(68, b"3.10.0"), field(69, 1))


class Board:
    def __init__(self, samples=10**9):
        self.samples = samples  # the connection is cut after this many
        self.enabled = 0
        self.digital = False
        self.streaming = threading.Event()
        self.lock = threading.Lock()
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.port = self.listener.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            link, _ = self.listener.accept()
            pending = b""
            while data := self.receive(link):
                pending += data
                *lines, pending = pending.split(b"\n")
                for line in lines:
                    self.answer(link, line.decode().strip())
            self.streaming.clear()

    @staticmethod
    def receive(link):
        try:
            return link.recv(4096)
        except OSError:
            return b""

    def send(self, link, data):
        with self.lock:
            link.sendall(data)

    def answer(self, link, command):
        name, _, value = command.partition(" ")
        name = name.lower()
        if name == "system:sysinfopb?":
            self.send(link, STATUS)
        elif name == "*idn?":
            self.send(link, b"DAQiFi,Nq1,1,01-02\r\n")
        elif name == "system:streamdata?":
            self.send(link, b"1\r\n" if self.streaming.is_set() else b"0\r\n")
        elif name == "enable:voltage:dc":
            self.enabled = int(value)
        elif name == "dio:port:enable":
            self.digital = value.strip() == "1"
        elif name == "system:startstreamdata":
            self.streaming.set()
            threading.Thread(target=self.stream, args=(link, int(value)), daemon=True).start()
        elif name == "system:stopstreamdata":
            self.streaming.clear()
        elif name.endswith("?"):
            self.send(link, b'0,"No error"\r\n')

    def stream(self, link, rate):
        inputs = [n for n in range(16) if self.enabled >> n & 1]
        began = time.monotonic()
        for number in range(self.samples):
            time.sleep(max(0, began + number / rate - time.monotonic()))
            if not self.streaming.is_set():
                return
            stamp = field(1, int(began * TICKS_PER_SECOND + number * TICKS_PER_SECOND / rate) % 2**32)
            values = b"".join(varint((n + 1) * COUNTS_PER_VOLT << 1) for n in inputs)
            # The digital lines come in a message of their own, as some firmware sends them.
            frames = message(stamp, field(2, values))
            if self.digital:
                frames += message(stamp, field(5, b"\x05\x00"))
            self.send(link, frames)
        link.shutdown(socket.SHUT_RDWR)


def run(app, board, *arguments):
    command = ["dotnet", str(app), "--ip", "127.0.0.1", "--port", str(board.port), *map(str, arguments)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    return result, f"{' '.join(command)}\n{result.stdout}\n{result.stderr}"


def check_csv_has_a_column_for_each_input(app):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "samples.csv"
        result, context = run(app, Board(), "--channels", 10, "--rate", 100, "--limit", 20, "--format", "csv", "--output", path)
        assert result.returncode == 0, context
        rows = list(csv.DictReader(path.open()))
        assert list(rows[0]) == ["Time", "AI1 (V)", "AI3 (V)"], rows[0]
        assert len(rows) == 20, len(rows)
        for row in rows:
            assert abs(float(row["AI1 (V)"]) - 2) < 0.01 and abs(float(row["AI3 (V)"]) - 4) < 0.01, row


def check_stdout_is_only_csv(app):
    result, context = run(
        app, Board(), "--channels", 10, "--rate", 100, "--limit", 20, "--format", "csv", "--show-status", "--connect-attempts", 2)
    assert result.returncode == 0, context
    header, *rows = csv.reader(result.stdout.splitlines())
    assert header == ["Time", "AI1 (V)", "AI3 (V)"] and len(rows) == 20, context
    for _, ai1, ai3 in rows:
        assert abs(float(ai1) - 2) < 0.01 and abs(float(ai3) - 4) < 0.01, context
    assert "Connected to" in result.stderr and "20 sample(s)" in result.stderr, context


def check_json_lines_join_analog_and_digital(app):
    result, context = run(
        app, Board(), "--channels", 3, "--digital", "--rate", 50, "--limit", 10, "--format", "jsonl", "--show-status")
    assert result.returncode == 0, context
    rows = [json.loads(line) for line in result.stdout.splitlines()]
    assert len(rows) == 10, context
    for row in rows:
        assert [round(value, 2) for value in row["analog"]] == [1, 2] and row["digital"] == 5, row


def check_the_duration_ends_the_stream(app):
    result, context = run(app, Board(), "--rate", 100, "--duration", 1)
    assert result.returncode == 0, context
    count = result.stdout.count("AI0=1.00")
    assert 80 <= count <= 130 and f"{count} sample(s)" in result.stdout, context


def check_too_few_samples_are_reported(app):
    result, context = run(app, Board(), "--rate", 10, "--limit", 3, "--min-samples", 4)
    assert result.returncode == 2, context


def check_a_lost_connection_is_an_error(app):
    result, context = run(app, Board(samples=20), "--rate", 100, "--duration", 30)
    assert result.returncode == 1 and "Error:" in result.stderr, context


def check_a_wrong_input_is_refused(app):
    for channels in ("65536", "0x3"):
        result, context = run(app, Board(), "--channels", channels)
        assert result.returncode == 1 and "Error:" in result.stderr, context


def check_a_capture_keeps_the_names_of_the_inputs(app):
    with tempfile.TemporaryDirectory() as directory:
        log, out = Path(directory) / "capture.bin", Path(directory) / "capture.csv"
        result, context = run(
            app, Board(), "--channels", 10, "--rate", 100, "--duration", 1, "--sd-capture-parse", log, "--sd-export-csv", out)
        assert result.returncode == 0, context
        rows = list(csv.DictReader(out.open()))
        assert list(rows[0]) == ["Time", "AI1 (V)", "AI3 (V)", "DIO"], rows[0]
        assert abs(float(rows[-1]["AI1 (V)"]) - 2) < 0.01 and abs(float(rows[-1]["AI3 (V)"]) - 4) < 0.01, rows[-1]


def check_a_capture_never_exports_over_itself(app):
    with tempfile.TemporaryDirectory() as directory:
        log = Path(directory) / "test.bin"
        for option in ("--sd-export-csv", "--output"):
            result, context = run(app, Board(), "--rate", 100, "--duration", 1, "--sd-capture-parse", log, option, log)
            assert result.returncode == 1 and option in result.stderr and not log.exists(), context


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 tests/live_stream.py <built CLI .dll>")
    app = Path(sys.argv[1]).resolve()
    checks = [value for name, value in globals().items() if name.startswith("check_")]
    for check in checks:
        check(app)
        print(f"ok  {check.__name__[6:].replace('_', ' ')}", flush=True)
    print(f"PASS: {len(checks)} live stream checks")


if __name__ == "__main__":
    main()
