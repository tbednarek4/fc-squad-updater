# FC Squad Updater

A lightweight, unofficial desktop utility for downloading, decompressing, and applying the latest FC27 squad updates to Switch `DATA` save files offline.

## Features

- **In-memory patching pipeline:** Downloads `rosterupdate.xml` and the compressed squad payload directly into RAM, avoiding temporary files on disk.
- **Native RefPack (QFS) decompression:** Clean Python implementation of EA's LZ77/RefPack decompressor using `bytearray` and `memoryview`.
- **Responsive PyQt6 interface:** Runs network I/O and binary patching on a background `QThread` so the GUI never freezes.
- **Safe automatic backups:** When patching in place, automatically backs up the original `DATA` file to `orig-DATA` only after the download and patch succeed.

## Project Structure

```text
.
├── backend.py          # Network fetching, RefPack decompressor, and DATA patcher
├── frontend.py         # PyQt6 desktop GUI and QThread worker
├── squad-footer.bin    # Binary footer appended to the unpacked squad DB
└── pyproject.toml      # Project metadata, dependencies, and tool configuration
```

## Getting Started

### Prerequisites

- Python 3.11 – 3.14

### Installation

```bash
git clone https://github.com/tbednarek4/fc-squad-updater.git
cd fc-squad-updater
pip install -e .
```

For development (testing, linting, and building executables):

```bash
pip install -e ".[dev]"
```

### Usage

Run the application from the repository root:

```bash
python frontend.py
```

Or via the installed entry point:

```bash
fc-squad-updater
```

1. Choose your **Game version**.
2. Click **Select File...** and pick your `DATA` file.
3. *(Optional)* Click **Select Folder...** to save the patched `DATA` file elsewhere. Leaving this blank updates the file in place and preserves your original as `orig-DATA`.
4. Click **Update Squad File**.

## Building a Standalone Executable (Windows)

Build a single-file executable with PyInstaller from a clean environment:

```powershell
pyinstaller --clean --onefile --windowed --name "FC Squad Updater" --add-data "squad-footer.bin;." frontend.py
```

The compiled executable will be placed in `dist\FC Squad Updater.exe`.

## Acknowledgements

- Inspired by and based on the squad file format reverse-engineering by [xAranaktu/FIFASquadFileDownloader](https://github.com/xAranaktu/FIFASquadFileDownloader).

## License

This project is licensed under the MIT License.
