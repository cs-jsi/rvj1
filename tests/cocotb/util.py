# Copyright 2026, Jožef Stefan Institute and University of Ljubljana, Slovenia
# Apache 2.0 License, see LICENSE file in root directory
# SPDX-License-Identifier: Apache-2.0
#

import os
import re
from subprocess import run
from elftools.elf.elffile import ELFFile
import logging

_log = logging.getLogger("util")

DEFAULT_ARGS = [
     "-Wno-fatal", 
     "--no-stop-fail", 
     "-Wno-REDEFMACRO"
]

MAIN_MK = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../Makefile")
)
if not os.path.exists(MAIN_MK):
    raise FileNotFoundError(f"Could not find makefile: {MAIN_MK}")

def get_make_var(var_name, makefile=MAIN_MK):
    try:
        output = run(
            ["make", "-f", MAIN_MK, "-p", var_name],
            capture_output=True
        ).stdout.decode('ascii')
    except Exception as e:
        print(f"Error retrieving make variable {var_name}: {e}")
    pattern = rf"^{re.escape(var_name)}\s*:?=\s*(.*)$"
    res = re.search(pattern, output, re.MULTILINE)
    if res is None:
        raise ValueError(f"Variable {var_name} not found in {MAIN_MK}.")
    return res.groups()[0]

def run_make(makefile, config, target="all"):
    env = os.environ.copy()
    if config:
        env["CONFIG"] = config
    make_cmd =  ["make", "-f", str(makefile), target]
    _log.info(f"Running make {str(make_cmd)} with config {config}.")
    output = run(
        make_cmd,
        env=env,
        capture_output=True
    )
    if output.returncode != 0:
        raise RuntimeError(
            f"Failed to run make command: {str(make_cmd)}. Got output: {output.stderr.decode('ascii')}."
        )
    return output.stdout.decode('ascii')

CONFIG_DIR = get_make_var("CONFIG_DIR")
if not os.path.exists(CONFIG_DIR):
    raise FileNotFoundError(f"Could not find config dir: {CONFIG_DIR}")

def get_config_var(var_name, config):
    config_mk = os.path.abspath(
        os.path.join(CONFIG_DIR, f"{config}.mk") 
    )
    return get_make_var(var_name, makefile=config_mk)

def get_valid_configs():
    configs = []
    for entry in os.listdir(CONFIG_DIR):
        entry_path = os.path.join(CONFIG_DIR, entry)
        if os.path.isfile(entry_path) and entry.endswith(".mk"):
            configs.append(entry[:-3]) # remove .mk
    return configs

def get_buildargs(config, WAVES=False, sim='verilator'):
    root_dir =  get_make_var("ROOT_DIR")
    buildargs = DEFAULT_ARGS
    if config in get_valid_configs():
        buildargs += ["-f", f"{root_dir}/build/{config}/config/sim_sources.flist"]
    else:
        buildargs += ["-f", f"{root_dir}/build/{config}/sim_sources.flist"]
    if WAVES:
        if sim == "verilator":
            buildargs += ['--trace', '--trace-structs']
    return  buildargs


def gen_bender_flist(config):
    if config in get_valid_configs():
        run_make(makefile=MAIN_MK, config=config, target="sim_flist")
    else:
        run_make(makefile=MAIN_MK, config=None, target=f"sim_flist_{config}")

def swap_bytes(data: str) -> str:
    "Swaps bytes in a hex string"
    if len(data) % 2 != 0:
        raise ValueError("Hex string must have even length")
    swapped = ''.join([data[i:i+2] for i in range(0, len(data), 2)][::-1])
    return swapped

def elf2hex(elf_file) -> str:
    "Transforms .elf file to hex and writes it to hex_file"
    with open(elf_file, 'rb') as f:
        elf = ELFFile(f)
        # Segment 0 is the program header, segments 1-4 are the loadable segments
        assert elf.get_segment(1)['p_type'] == 'PT_LOAD' # debug exception
        assert elf.get_segment(2)['p_type'] == 'PT_LOAD' # debug rom
        assert elf.get_segment(3)['p_type'] == 'PT_LOAD' # text
        assert elf.get_segment(4)['p_type'] == 'PT_LOAD' # data
        assert elf.get_segment(5)['p_type'] == 'PT_NULL' # end of program
        dbg_rom_hex = "\n".join(map(swap_bytes, elf.get_segment(1).data().hex('\n', 4).split('\n')))
        dbg_exc_hex = "\n".join(map(swap_bytes, elf.get_segment(2).data().hex('\n', 4).split('\n')))
        text_hex = "\n".join(map(swap_bytes, elf.get_segment(3).data().hex('\n', 4).split('\n')))
        data_hex = "\n".join(map(swap_bytes, elf.get_segment(4).data().hex('\n', 4).split('\n')))
        # word addresses relative to memory base for debug segments, the addresses are absolute, 
        # for text and data segments, the addresses are relative to 0x8000_0000
        for i in range(1, 5):
            assert elf.get_segment(i)['p_paddr'] % 4 == 0, 'Addresses must be word aligned.'
        dbg_rom_addr_w = int(elf.get_segment(1)['p_paddr'] / 4)
        dbg_exc_addr_w = int(elf.get_segment(2)['p_paddr'] / 4)
        text_addr_w = int((elf.get_segment(3)['p_paddr'] - 0x8000_0000) / 4)
        data_addr_w = int((elf.get_segment(4)['p_paddr'] - 0x8000_0000) / 4)
    dbg_hex  = f"@{dbg_exc_addr_w:08x}\n{dbg_exc_hex}\n@{dbg_rom_addr_w:08x}\n{dbg_rom_hex}"
    if dbg_exc_hex == '' and  dbg_rom_hex == '':
        dbg_hex = "00000000" # Dummy debug rom
    main_hex = f"@{text_addr_w:08x}\n{text_hex}"
    if data_hex != '':
        main_hex += f"\n@{data_addr_w:08x}\n{data_hex}"
    main_hex_file = elf_file.with_suffix('.hex')
    dbg_hex_file =  elf_file.with_suffix('.dbg.hex')
    with open(main_hex_file, 'w') as f:
        f.write(main_hex)
    with open(dbg_hex_file, 'w') as f:
        f.write(dbg_hex)
    return main_hex_file, dbg_hex_file

def get_exit_addr(elf_file) -> int:
    "Based on the elf file determines the exit address"
    with open(elf_file, 'rb') as f:
        elf = ELFFile(f)
        for section in elf.iter_sections():
            if section.name == ".symtab":
                exit_symbol = get_exit_symbol(sym_section=section)
                if exit_symbol:
                    exit_addr = exit_symbol[0]["st_value"]
                    return exit_addr

    raise KeyError(f"Symbol '{exit_symbol}' not found")

def get_exit_symbol(sym_section) -> str:
    "Based on the elf file determines the exit symbol"
    candidates = ["write_tohost", "tohost_exit", "_end"]
    for candidate in candidates:
        exit_symbol = sym_section.get_symbol_by_name(candidate)
        if exit_symbol:
            return exit_symbol
    raise KeyError("No exit symbol found in ELF file")

def get_elf_flags(elf_file) -> dict:
    "Check if there are any flags for the test in the elf file."
    with open(elf_file, 'rb') as f:
        elf = ELFFile(f)
        rodata_sec = elf.get_section_by_name('.rodata')
        if rodata_sec is not None:
            rodata = rodata_sec.data().decode('ascii')
        else:
            rodata = ""
    return {
        'enable_debug_seq': int('enable_debug_seq=1' in rodata), 
        'enable_irq_seq': int('enable_irq_seq=1' in rodata)
    }