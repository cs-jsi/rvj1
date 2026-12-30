from pathlib import Path
import re
import sys
import argparse

def find_label(name, lines):
    pattern = rf"^\s*{re.escape(name)}\s*:"
    found = [i for i, line in enumerate(lines) if re.match(pattern, line)]
    if len(found) != 1:
        raise SystemExit(f"Expected exactly one {name}: label; found {len(found)}")
    return found[0]

def add_debug_section(input_asm, output_asm):
    src = Path(input_asm)
    dst = Path(output_asm)
    lines = src.read_text().splitlines(keepends=True)

    rom = find_label("debug_rom", lines)
    exc = find_label("debug_exception", lines)
    end = find_label("instr_end", lines)  # First label that should remain in .text

    if not rom < exc < end:
        raise SystemExit("Expected debug_rom, then debug_exception, then instr_end")

    if any(".pushsection .debug_rom" in line or
        ".pushsection .debug_exception" in line for line in lines):
        raise SystemExit("Debug sections appear to be already wrapped")

    before = {
        rom: ['.pushsection .debug_rom, "ax", @progbits\n'],
        exc: [
            ".popsection\n",
            '.pushsection .debug_exception, "ax", @progbits\n',
        ],
        end: [".popsection\n"],
    }

    out = []
    for i, line in enumerate(lines):
        out.extend(before.get(i, []))
        out.append(line)

    dst.write_text("".join(out))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        prog='add_debug_section',
        description='Adds debug_rom and debug_exception sections to the assembly file'
    )
    parser.add_argument('--input_asm', help='Input assembly file.')
    parser.add_argument('--output_asm', help='Output assembly file.')
    args = parser.parse_args()
    add_debug_section(args.input_asm, args.output_asm)
