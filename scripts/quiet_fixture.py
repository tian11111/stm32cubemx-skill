#!/usr/bin/env python3
"""Generate and build the fixed F103 fixture using CubeMX -q."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from bootstrap_fixture import cube_path
from doctor import probe_quiet, quiet_command
from prepare_fixture import verify_firmware, verify_ioc


def run_logged(argv, cwd, log, timeout):
    with log.open('wb') as output:
        try:
            run = subprocess.run(argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=output,
                                 stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            raise ValueError(f'{log.stem} timed out after {timeout} seconds; see {log}') from exc
    if run.returncode != 0:
        raise ValueError(f'{log.stem} exited with code {run.returncode}; see {log}')


def restore_system_sources(cubemx, project, version, transcript, log):
    failures = [line for line in transcript.splitlines() if 'FileNotFoundException' in line]
    if not failures:
        return []

    # CubeMX 6.18.1 registers the right CMake sources but prepends the project path twice when copying them.
    src = project / 'Src'
    expected = {f'{project}{os.sep}{src / name} (': name for name in ('sysmem.c', 'syscalls.c')}
    missing = set()
    for line in failures:
        invalid_path = line.partition('FileStreamsReadnWrite: java.io.FileNotFoundException: ')[2]
        name = next((name for path, name in expected.items() if invalid_path.startswith(path)), None)
        if os.name != 'nt' or version != '6.18.1' or not name or (src / name).exists():
            raise ValueError(f'CubeMX -q reported a generation error; see {log}')
        missing.add(name)

    try:
        with ZipFile(cubemx) as archive:
            templates = {name: archive.read(f'templates/{name}') for name in sorted(missing)}
    except (BadZipFile, KeyError) as exc:
        raise ValueError(f'Could not read the GCC source templates from {cubemx}: {exc}; see {log}') from exc
    for name, content in templates.items():
        with (src / name).open('xb') as output:
            output.write(content)
    return list(templates)


def generate_and_build(cubemx, firmware, destination):
    cubemx = cubemx.resolve(strict=True)
    firmware = firmware.resolve(strict=True)
    destination = destination.resolve()
    if destination.exists() or firmware in destination.parents or destination in firmware.parents:
        raise ValueError('destination must be a new directory separate from the source firmware')
    version = probe_quiet(cubemx)
    verify_firmware(firmware)
    cmake = shutil.which('cmake')
    if not cmake:
        raise ValueError('CMake is required on PATH to build the F103 fixture')

    destination.mkdir()
    copied = destination / 'firmware-f1'
    shutil.copytree(firmware, copied)
    output = destination / 'output'
    output.mkdir()
    home = destination / 'cubemx-home'
    home.mkdir()
    project = output / 'FixedF103Patched'
    script = destination / 'generate.txt'
    script.write_text('\n'.join([
        'load STM32F103C(8-B)Tx',
        'set pin PA5 GPIO_Output',
        'project name FixedF103Patched',
        'project path ' + cube_path(output),
        'project toolchain CMake',
        'project setCustomFWPath ' + cube_path(copied),
        'project couplefilesbyip 1',
        'project generate',
        'exit',
        '',
    ]), encoding='utf-8')
    log = destination / 'cubemx.log'
    run_logged(quiet_command(cubemx, home, script), cubemx.parent, log, timeout=300)
    transcript = log.read_text(encoding='utf-8', errors='replace')
    generation_errors = ('OutOfMemoryError', 'Problem in the project generation',
                         'Problem in the update of the project', 'Error in Project Generation')
    if re.search(r'(?m)^(?:[0-9]+ )?KO[ \t]*$', transcript) or any(
        error in transcript for error in generation_errors
    ):
        raise ValueError(f'CubeMX -q reported a generation error; see {log}')
    restored = restore_system_sources(cubemx, project, version, transcript, log)
    for name in ('FixedF103Patched.ioc', 'Src/gpio.c', 'Src/sysmem.c', 'Src/syscalls.c',
                 'CMakeLists.txt', 'CMakePresets.json'):
        if not (project / name).is_file():
            raise ValueError(f'CubeMX -q did not generate {name}; see {log}')
    verify_ioc(project / 'FixedF103Patched.ioc')

    run_logged([cmake, '--preset', 'Debug'], project, destination / 'configure.log', timeout=180)
    run_logged([cmake, '--build', '--preset', 'Debug', '-j', '1'], project,
               destination / 'build.log', timeout=300)
    elf = project / 'build/Debug/FixedF103Patched.elf'
    if not elf.is_file() or elf.stat().st_size == 0:
        raise ValueError(f'Build completed without the expected firmware: {elf}')
    return {'result': 'pass', 'cubemx_version': version, 'project': str(project), 'elf': str(elf),
            'restored_system_sources': restored}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cubemx', required=True, type=Path, help='path to the CubeMX executable')
    parser.add_argument('--firmware', required=True, type=Path, help='local STM32Cube FW_F1 V1.8.7 directory')
    parser.add_argument('--destination', required=True, type=Path, help='new fixture workspace')
    args = parser.parse_args()
    try:
        result = generate_and_build(args.cubemx, args.firmware, args.destination)
    except (OSError, ValueError, ET.ParseError) as exc:
        result = {'result': 'error', 'error': str(exc)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['result'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
