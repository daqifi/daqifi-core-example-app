![DAQiFi Core CLI: DAQiFi Core from the command line](.github/images/readme-banner.webp)

# DAQiFi Core CLI

[![.NET: 10](https://img.shields.io/badge/.NET-10-0083B7?style=flat-square)](https://dotnet.microsoft.com/download/dotnet/10.0)
[![License: MIT](https://img.shields.io/badge/license-MIT-0083B7?style=flat-square)](LICENSE)

**[Quick start](#quick-start)** · **[Options](#options)** · **[Test a change of Core](#test-a-change-of-daqifi-core)** · **[Report a problem](https://github.com/daqifi/daqifi-core-example-app/issues)** · **[daqifi.com](https://daqifi.com/)**

A command-line program for [DAQiFi Nyquist](https://daqifi.com/) devices, and an example of how to use
[DAQiFi Core](https://github.com/daqifi/daqifi-core) in your own code. It finds a device, streams its inputs, works with
its SD card and updates its firmware. [Program.cs](Program.cs) is the code to read.

## Quick start

You need the .NET 10 SDK, and a Nyquist on USB or on your network.

```bash
git clone https://github.com/daqifi/daqifi-core-example-app.git
cd daqifi-core-example-app
dotnet run -- --discover          # devices on the network
dotnet run -- --discover-serial   # devices on USB
```

Stream analog inputs 0 and 1 at 10 Hz for 10 seconds:

```bash
dotnet run -- --ip 192.168.1.44 --channels 3 --rate 10 --duration 10
```

Over USB, name the port instead, for example `COM3`, `/dev/ttyACM0` or `/dev/cu.usbmodem101`:

```bash
dotnet run -- --serial /dev/cu.usbmodem101 --channels 3 --rate 10 --duration 10
```

Save the samples to a file:

```bash
dotnet run -- --serial /dev/cu.usbmodem101 --channels 3 --format csv --output samples.csv
```

## Options

`dotnet run -- --help` lists them too.

### Connection and discovery

| Option | What it does |
| --- | --- |
| `--ip <address>`, `--port <number>` | Connect over the network. The port is 9760 by default |
| `--serial <port>`, `--baud <rate>` | Connect over USB |
| `--connect-timeout <seconds>`, `--connect-attempts <n>` | How long and how often to try. The defaults are 5 seconds and 1 attempt |
| `--discover`, `--discover-serial` | List the devices on the network, or the serial ports |
| `--discover-timeout <seconds>` | How long to look on the network (default 5) |
| `--watch`, `--watch-serial` | Go on looking, and print `[+]` or `[-]` when a device comes or goes. Ends after `--duration`, or with Ctrl+C |
| `--show-status` | Print the channels, firmware and serial number after connecting |
| `--lan-chip-info` | Print the firmware version of the WiFi module (USB only) |

### Streaming

| Option | What it does |
| --- | --- |
| `--channels <mask>` | The analog inputs, as a decimal bitmask: 1 is input 0, 3 is inputs 0 and 1, 7 is inputs 0 to 2 |
| `--rate <hz>` | Samples per second (default 100) |
| `--duration <seconds>` | How long to stream (default 10) |
| `--limit <count>` | Stop after this many messages |
| `--min-samples <count>` | End with exit code 2 if fewer messages came |
| `--format <text\|csv\|jsonl>` | `text` is one readable line per sample, `csv` is `timestamp,analog_values,digital_hex`, `jsonl` is one JSON object per line |
| `--output <path>` | Write the samples to a file |
| `--keep-connected` | Leave the connection open after the stream |

### SD card

Use USB for the card if you can. Over WiFi, DAQiFi Core refuses a card command that the firmware of the device doesn't
support.

| Option | What it does | Connection |
| --- | --- | --- |
| `--sd-list` | List the files | USB, or WiFi if the firmware supports it |
| `--sd-storage` | Show the free, used and total space | USB, or WiFi if the firmware supports it |
| `--sd-download <filename>` | Download a file and parse it | USB, or WiFi if the firmware supports it |
| `--sd-download-to <path>` | A file or folder for the download. The default is the current folder | |
| `--overwrite` | Let the download replace a file on your computer | |
| `--sd-delete <filename>` | Delete a file from the card | USB, or WiFi if the firmware supports it |
| `--sd-log-start` | Record to the card. `--duration` ends it | USB |
| `--sd-log-format <format>` | `protobuf` (default), `json` or `csv` | |
| `--sd-log-stop` | Stop recording | USB or WiFi |
| `--sd-format` | Format the card. This erases everything on it | USB |
| `--sd-parse <path>` | Parse a `.bin` recording on your computer | |
| `--sd-export-csv <path>` | With `--sd-parse`, write the samples as CSV | |
| `--sd-capture-parse <path>` | Write a live stream to a file, then parse it | USB or WiFi |

For example, download a recording into a folder:

```bash
dotnet run -- --serial /dev/cu.usbmodem101 \
  --sd-download log_20260206_101851.bin --sd-download-to ~/captures/
```

### Firmware

| Option | What it does |
| --- | --- |
| `--fw-download-latest <folder>` | Download the latest firmware |
| `--fw-download-tag <tag> <folder>` | Download the firmware of one release, for example `v3.10.0` |
| `--fw-update-hex <path>` | Update the device from a file (USB only) |
| `--fw-update-latest <folder>` | Download the latest firmware, then update the device (USB only) |

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success |
| `1` | The connection or the stream failed |
| `2` | Fewer messages than `--min-samples` |

## Test a change of DAQiFi Core

The program uses the published `Daqifi.Core` package. To run it with your own copy of DAQiFi Core, give the path of its
project. The exit code says if enough data came, so a script or an AI agent can check a change on a real device:

```bash
dotnet run -p:DaqifiCoreProjectPath=/path/to/daqifi-core/src/Daqifi.Core/Daqifi.Core.csproj -- \
  --ip 192.168.1.44 --channels 3 --rate 10 --duration 10 \
  --min-samples 5 --format jsonl --output /tmp/daqifi-samples.jsonl
```

## If something is wrong

- **The connection times out.** Check the address with `--discover`, and that the WiFi of the device is on.
- **No samples come.** Check `--channels` and `--rate`.

## The DAQiFi family

| Project | What it is |
| --- | --- |
| [DAQiFi App](https://github.com/daqifi/daqifi-app) | See, record and analyze live signals on Windows, macOS, Linux, Android and iOS |
| [DAQiFi Live](https://github.com/daqifi/daqifi-live) | The same signals in a web page, with nothing to install: [live.daqifi.com](https://live.daqifi.com/) |
| [DAQiFi Monitor](https://github.com/daqifi/daqifi-monitor) | Long recordings on the device, collected for you and readable from anywhere (beta) |
| [DAQiFi Core](https://github.com/daqifi/daqifi-core) | The .NET SDK, and an MCP server for AI assistants |
| [DAQiFi Python](https://github.com/daqifi/daqifi-python-core) | The Python library, with notebooks, Home Assistant and Node-RED |
| [DAQiFi for LabVIEW](https://github.com/daqifi/daqifi-labview) | A module for the Python Node, and VIs |
| [DAQiFi for MATLAB](https://github.com/daqifi/daqifi-matlab) | A MATLAB package to read, record and stream, and to open recordings (beta) |
| [Nyquist Firmware](https://github.com/daqifi/daqifi-nyquist-firmware) | The firmware that runs on every Nyquist |
| [Nyquist Hardware](https://github.com/daqifi/daqifi-nyquist-hardware) | Open schematics |

---

Made by [DAQiFi](https://daqifi.com/) · [Contact](https://daqifi.com/contact-us/) · [MIT license](LICENSE)
