# Used to annotate ELF files with simulation options from riscv-dv.
import argparse
import yaml
import tempfile
import shutil
from elftools.elf.elffile import ELFFile
from pathlib import Path
import subprocess



def add_yaml_rodata(yaml_path, input_file, output_file):
    config = yaml.safe_load(Path(yaml_path).read_text())
    testdict = dict([(test["test"], test) for test in config])
    testname = input_file.split('/')[-1].split('.')[0][:-2]
    sim_opts = testdict[testname].get("sim_opts", {})

    # No data: leave the ELF unchanged.
    if not sim_opts:
        shutil.copy2(input_file, output_file)
        return

    # Validate and convert YAML integers into raw bytes.
    data = bytes(sim_opts, 'ascii')
    with open(input_file, "rb") as f:
        elf = ELFFile(f)
        has_rodata = elf.get_section_by_name(".rodata") is not None

    with tempfile.TemporaryDirectory() as tmp:
        data_file = Path(tmp) / "rodata.bin"
        data_file.write_bytes(data)

        section_option = (
            "--update-section" if has_rodata else "--add-section"
        )

        subprocess.run([
            "riscv64-unknown-elf-objcopy",
            section_option, f".rodata={data_file}",
            "--set-section-flags",
            ".rodata=alloc,load,readonly,data,contents",
            input_file,
            output_file,
        ], check=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        prog='get_annotations',
        description='Used to annotate ELF files with simulation option from riscv-dv'
    )
    parser.add_argument('--testlist', help='YAML testlist in riscv-dv style.')
    parser.add_argument('--input_file', help='Input ELF file.')
    parser.add_argument('--output_file', help='Output ELF file.')
    args = parser.parse_args()
    add_yaml_rodata(args.testlist, args.input_file, args.output_file)

