"""Rebuild the presentation assets of the original Lead Safari cartridge."""

import argparse
import hashlib
import re
from pathlib import Path

from PIL import Image


HERE = Path(__file__).resolve().parent
BASE_SHA = "e64ebaac237278460173baf34ffbb96c26fcc24e0bc13575ff16206a871a1a12"
BANK = 0x4000


def background(rom, name, descriptor, palette, free, *, shared_palette=False):
    """Compile a four-colors-per-tile PNG into the existing GB Studio background."""
    with Image.open(HERE / f"{name}.png") as image:
        if image.mode != "P" or image.size != (160, 144):
            raise ValueError(f"{name}: expected an indexed 160 x 144 PNG")
        colors = image.getpalette()
        tiles = {}
        tilemap, attrs = bytearray(), bytearray()
        for y in range(0, 144, 8):
            for x in range(0, 160, 8):
                pixels = image.crop((x, y, x + 8, y + 8)).tobytes()
                pal = pixels[0] // 4
                if pal >= 6 or any(p // 4 != pal for p in pixels):
                    raise ValueError(f"{name}: tile at {x},{y} must use one BG palette (0-5)")
                tile = bytes(
                    sum(((p >> plane) & 1) << (7 - i) for i, p in enumerate(pixels[row:row+8]))
                    for row in range(0, 64, 8) for plane in (0, 1)
                )
                index = tiles.setdefault(tile, len(tiles))
                if index >= 256:
                    raise ValueError(f"{name}: more than 128 tiles per VRAM bank")
                tilemap.append(index % 128)
                attrs.append(pal | (8 if index >= 128 else 0))

    def file_offset(pointer):
        bank, low, high = pointer
        return bank * BANK + (low | high << 8) - BANK

    # Keep both VRAM banks in the signed $9000 tile range, away from sprites and UI.
    ordered = list(tiles)
    for vram in (0, 1):
        chunk = ordered[vram * 128:(vram + 1) * 128]
        slot = descriptor + 2 + 3 * vram
        if chunk:
            data = len(chunk).to_bytes(2, "little") + b"".join(chunk)
            if free + len(data) > 52 * BANK or rom[free:free+len(data)] != b"\xff" * len(data):
                raise ValueError("Background data does not fit in reserved ROM bank 51")
            rom[slot:slot+3] = bytes([51]) + (BANK + free % BANK).to_bytes(2, "little")
            rom[free:free+len(data)] = data
            free += len(data)
        else:
            rom[slot:slot+3] = bytes(3)

    for slot, data in ((descriptor + 8, tilemap), (descriptor + 11, attrs)):
        offset = file_offset(rom[slot:slot+3])
        rom[offset:offset+len(data)] = data
    for pal in {a & 7 for a in attrs}:
        for i in range(4 * pal, 4 * pal + 4):
            rgb = colors[3*i:3*i+3]
            bgr555 = sum(round(v * 31 / 255) << (5 * channel) for channel, v in enumerate(rgb))
            offset = palette + 2 * i
            color = bgr555.to_bytes(2, "little")
            if shared_palette and color != rom[offset:offset+2]:
                raise ValueError(f"{name}: color {i} belongs to a shared scene palette")
            rom[offset:offset+2] = color
    return free


def dialogue(rom):
    # The VM reads inline text through its NUL. Keep the next opcode and every
    # branch target at its original address, including for the six-choice menu.
    edits = (
        (180, "ASK ABOUT THEM\nTHE NUMBERS\nTHE LATEST\nTHE SIGNAL\nTHE CREW\nDONE HERE",
         "WHAT DO THEY DO?\nHOW BIG?\nANY NEWS?\nBUYING CLUES?\nCONTACTS?\nTHANKS!"),
        (77, "NO NEWS ON FILE FOR\nTHEM YET.", "NO CLIPPINGS ON\nTHIS ONE YET."),
        (103, "NO STRONG SIGNAL ON\nFILE YET.", "NO CLEAR BUYING\nCLUE ON FILE."),
        (16, "NO STRONG BUYING SIGNAL\nRIGHT NOW. A SLOW-BURN\nLEAD.",
         "NO CLEAR SIGNAL YET.\nI'LL KEEP AN EAR\nTO THE GROUND."),
    )
    for count, old, new in edits:
        before, after = (s.encode("ascii") + b"\0" for s in (old, new))
        if len(before) != len(after) or rom.count(before) != count:
            raise ValueError(f"Dialog slot size or count mismatch for {old!r}")
        rom[:] = rom.replace(before, after)


def title_music(rom):
    text = (HERE / "doorstep.score").read_text(encoding="ascii")
    lines = "\n".join(line for line in text.splitlines() if not line.startswith("#"))
    sections = re.split(r"^\[([^]]+)\]$", lines, flags=re.MULTILINE)
    patterns = ("call A", "reply A", "bass A", "brushes", "call B", "reply B", "bass B")
    if sections[0].strip() or tuple(sections[1::2]) != patterns:
        raise ValueError("Expected seven named patterns in cartridge order")
    drums = {"K": (12, 1), "S": (31, 2), "H": (36, 3)}
    semitones = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    for index, (name, body) in enumerate(zip(patterns, sections[2::2])):
        bars = [line.split() for line in body.strip().splitlines()]
        if len(bars) != 4 or any(len(bar) != 16 for bar in bars):
            raise ValueError(f"{name}: expected four 16-step bars")
        data = bytearray()
        for bar in bars:
            for step in bar:
                if step == ".":
                    note, instrument = 90, 0
                elif name == "brushes":
                    note, instrument = drums[step]
                else:
                    if not re.fullmatch(r"[A-G][2-8]", step):
                        raise ValueError(f"Invalid pitch {step!r} in {name}")
                    note = semitones[step[0]] + 12 * (int(step[1]) - 2)
                    instrument = 3 if name.startswith("reply") else 1
                data.extend((note, instrument << 4, 0))
        start = 0x460DE + index * 192
        rom[start:start+192] = data
    rom[0x4683C] = 7  # music timer ticks per row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rom = bytearray(args.original.read_bytes())
    if hashlib.sha256(rom).hexdigest() != BASE_SHA:
        parser.error(f"expected original ROM with SHA-256 {BASE_SHA}")
    if args.original.resolve() == args.output.resolve():
        parser.error("choose an output path distinct from the original ROM")
    free = background(rom, "atlas", 0xCB03B, 0xC41DF, 51 * BANK)
    background(rom, "porch", 0x53FEC, 0xC4A82, free, shared_palette=True)
    dialogue(rom)
    title_music(rom)
    rom[0x14E:0x150] = b"\0\0"
    rom[0x14E:0x150] = (sum(rom) & 0xFFFF).to_bytes(2, "big")
    args.output.write_bytes(rom)


if __name__ == "__main__":
    main()
