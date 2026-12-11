import requests
from xml.etree import ElementTree
from collections.abc import Callable
from pathlib import Path, PurePosixPath

DB_MAGIC = b"DB\x00\x08"
SQUADS_MARKER = b"SaveType_Squads"
DEFAULT_HEADERS = {"User-Agent": "Mozilla/5.0"}

GAME_URLS: dict[str, str] = {
    "FC 27": "https://eafc27.content.easports.com/fc/fltOnlineAssets/27A3C9F1-6B2E-4D7A-8C1F-2E9B5A4D6C7E/2027/"
}

def fetch_bytes(
    url: str, 
    *,
    session: requests.Session | None = None, 
    timeout: float = 15.0
) -> bytes:
    
    client = session or requests
    try:
        response = client.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"Failed to download {url}: {exc}") from exc
    return response.content


def _copy_backref(
    out: bytearray, 
    offset: int, 
    length: int
) -> None:
    
    start = len(out) - offset
    if offset >= length:
        out.extend(out[start : start + length])
    else:
        pattern = out[start:]
        full, rem = divmod(length, offset)
        out.extend(pattern * full)
        if rem:
            out.extend(pattern[:rem])


def unpack(data: bytes) -> bytes:
    outsz = int.from_bytes(data[2:5], "big")
    out = bytearray(DB_MAGIC)
    mv = memoryview(data)
    data_len = len(data)
    pos = 10  # Skip 2-byte magic, 3-byte size, initial 0xE0 op, and 4-byte DB header

    while pos < data_len:
        b0 = data[pos]
        pos += 1

        if b0 < 0x80:
            b1 = data[pos]
            pos += 1
            lit_len = b0 & 0x03
            copy_len = ((b0 >> 2) & 0x07) + 3
            offset = ((b0 & 0x60) << 3) + b1 + 1

        elif b0 < 0xC0:
            b1, b2 = data[pos], data[pos + 1]
            pos += 2
            lit_len = b1 >> 6
            copy_len = (b0 & 0x3F) + 4
            offset = ((b1 & 0x3F) << 8) + b2 + 1

        elif b0 < 0xE0:
            b1, b2, b3 = data[pos], data[pos + 1], data[pos + 2]
            pos += 3
            lit_len = b0 & 0x03
            copy_len = ((b0 & 0x0C) << 6) + b3 + 5
            offset = ((b0 & 0x10) << 12) + (b1 << 8) + b2 + 1

        elif b0 < 0xFC:
            lit_len = ((b0 & 0x1F) + 1) * 4
            out.extend(mv[pos : pos + lit_len])
            pos += lit_len
            continue

        else:
            lit_len = b0 & 0x03
            if lit_len:
                out.extend(mv[pos : pos + lit_len])
            break

        if lit_len:
            out.extend(mv[pos : pos + lit_len])
            pos += lit_len

        _copy_backref(out, offset, copy_len)

    return bytes(out[:outsz])


def _extract_nx_squad_loc(xml_bytes: bytes) -> str:
    root = ElementTree.fromstring(xml_bytes)
    for child in root[0]:
        if child.get("platform") == "nx":
            loc = child.findtext(".//dbMajorLoc")
            if loc:
                return loc
            break
    raise RuntimeError("Could not find 'nx' dbMajorLoc entry in rosterupdate.xml")


def update_squads(
    game_version: str,
    data_file: Path | str,
    output_dir: Path | str | None = None,
    on_status: Callable[[str], None] | None = None
) -> Path:
    
    content_url = GAME_URLS.get(game_version)
    if not content_url:
        raise ValueError(f"{game_version} is not supported yet.")

    data_path = Path(data_file)
    target_dir = Path(output_dir) if output_dir else data_path.parent
    output_path = target_dir / data_path.name

    in_place = output_path.resolve() == data_path.resolve()
    backup_path = data_path.with_name(f"orig-{data_path.name}")
    source_path = backup_path if (in_place and backup_path.exists()) else data_path

    if not source_path.is_file():
        raise FileNotFoundError(f"Could not find {data_path}")
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Output folder does not exist: {target_dir}")

    def report(message: str) -> None:
        if on_status is not None:
            on_status(message)

    with requests.Session() as session:
        report("Fetching rosterupdate.xml...")
        xml_bytes = fetch_bytes(
            f"{content_url}fc/fclive/genxtitle/rosterupdate.xml",
            session=session,
        )
        loc = _extract_nx_squad_loc(xml_bytes)
        bin_fname = PurePosixPath(loc).name

        report(f"Downloading {bin_fname}...")
        compressed_bytes = fetch_bytes(content_url + loc.lstrip("/"), session=session)

    report("Unpacking squad file...")
    db_bytes = unpack(compressed_bytes)

    report(f"Patching {output_path.name}...")
    BNRY_HEADER = (
        b"BNRY\x00\x00\x00\x02LTLE\x01\x01\x03\x00"
        b"\x00\x00cds\x01\x00\x00\x00\x00\x01\x03\x00\x00\x00cds"
    )
    BNRY_SIZE = 117_589
    BNRY_FOOTER = BNRY_HEADER + b"\x00" * (BNRY_SIZE - len(BNRY_HEADER))
    payload = db_bytes + BNRY_FOOTER
    buf = bytearray(source_path.read_bytes())

    replace_index = buf.find(DB_MAGIC)
    if replace_index == -1:
        raise ValueError(f"DB header not found in {source_path}")

    chunk = payload[: len(buf) - replace_index]
    buf[replace_index : replace_index + len(chunk)] = chunk

    squads_index = buf.find(SQUADS_MARKER)
    if squads_index != -1:
        zero_start = squads_index + len(SQUADS_MARKER)
        buf[zero_start : zero_start + 5] = b"\x00" * 5

    if in_place and not backup_path.exists():
        data_path.rename(backup_path)

    output_path.write_bytes(buf)
    return output_path