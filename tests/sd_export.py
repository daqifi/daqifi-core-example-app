"""Check that an export never harms a file that is already there, without a device.

Build the CLI, then run:
    python3 tests/sd_export.py bin/Debug/net10.0/Daqifi.Core.Cli.dll
"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile


def reading(index, **value):
    return json.dumps({"ts": index * 42_000, "ai": [{"ch": 0, **value}]}) + "\n"


GOOD = "".join(reading(index, val=1.5) for index in range(5))
# Volts first and then raw counts, with nothing to convert them: the export stops in the middle.
STOPS = "".join(reading(index, val=1.5) for index in range(5000)) + '{"units": "raw"}\n' + reading(5000, val=700)


def run(app, *arguments):
    result = subprocess.run(["dotnet", str(app), *map(str, arguments)], capture_output=True, text=True, timeout=60)
    return result, f"{arguments}\n{result.stdout}\n{result.stderr}"


def check_a_recording_is_never_written_over(app, folder):
    log = folder / "log.json"
    log.write_text(GOOD)
    (folder / "link.csv").symlink_to(log)
    (folder / "same").symlink_to(folder, target_is_directory=True)
    (folder / "sub").mkdir()
    for alias in (log, folder / "sub" / ".." / "log.json", folder / "link.csv", folder / "same" / "log.json"):
        for option in ("--sd-export-csv", "--output"):
            result, context = run(app, "--sd-parse", log, option, alias)
            assert result.returncode == 1 and option in result.stderr, context
            assert log.read_text() == GOOD, context


def check_a_hard_link_to_the_recording_does_not_empty_it(app, folder):
    log = folder / "log.json"
    log.write_text(GOOD)
    for option in ("--sd-export-csv", "--output"):
        alias = folder / f"alias{option}"
        alias.hardlink_to(log)
        result, context = run(app, "--sd-parse", log, option, alias)
        assert result.returncode == 0, context
        assert log.read_text() == GOOD, context
        assert len(alias.read_text().splitlines()) == (6 if option == "--sd-export-csv" else 5), context


def check_a_failed_export_keeps_the_older_file(app, folder):
    log, out = folder / "log.json", folder / "out.csv"
    out.write_text("older")
    for content in (STOPS, ""):
        log.write_text(content)
        result, context = run(app, "--sd-parse", log, "--sd-export-csv", out)
        assert result.returncode == 1 and result.stderr, context
        assert out.read_text() == "older" and log.read_text() == content, context
        assert sorted(path.name for path in folder.iterdir()) == ["log.json", "out.csv"], context


def check_a_complete_export_replaces_the_older_file(app, folder):
    log, real, out = folder / "log.json", folder / "real.csv", folder / "out.csv"
    log.write_text(GOOD)
    real.write_text("older")
    out.symlink_to(real)
    result, context = run(app, "--sd-parse", log, "--sd-export-csv", out)
    assert result.returncode == 0, context
    assert out.is_symlink() and len(real.read_text().splitlines()) == 6, context
    assert log.read_text() == GOOD, context


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 tests/sd_export.py <built CLI .dll>")
    app = Path(sys.argv[1]).resolve()
    checks = [value for name, value in globals().items() if name.startswith("check_")]
    for check in checks:
        with tempfile.TemporaryDirectory() as directory:
            check(app, Path(directory))
        print(f"ok  {check.__name__[6:].replace('_', ' ')}", flush=True)
    print(f"PASS: {len(checks)} export checks")


if __name__ == "__main__":
    main()
