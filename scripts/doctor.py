#!/usr/bin/env python3
"""Discover local tools and optionally verify CubeMX -q with a version script."""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def quiet_command(cubemx, workspace, script):
    if os.name == 'nt':
        java = cubemx.parent / 'jre/bin/java.exe'
        if not java.is_file():
            raise ValueError(f'CubeMX -q requires the bundled Java console launcher: {java}')
        # CubeMX 6.18.1 can execute -q commands before the startup catalog refresh finishes.
        return [str(java), f'-Duser.home={workspace}', '-Dfile.encoding=UTF8',
                '-DMX_UPDATER_SKIP_UPDATE=1',
                '--add-opens=java.desktop/java.awt=ALL-UNNAMED',
                '--add-exports=java.desktop/sun.awt=ALL-UNNAMED',
                '-Djavax.net.ssl.trustStoreType=WINDOWS-ROOT', '-jar', str(cubemx), '-q', str(script)]
    return [str(cubemx), '-q', str(script)]


def probe_quiet(cubemx):
    """Run a harmless script and require evidence that CubeMX executed it."""
    try:
        with tempfile.TemporaryDirectory(prefix='cubemx-quiet-') as tmp:
            workspace = Path(tmp)
            script = workspace / 'version.txt'
            script.write_text('get version\nexit\n', encoding='ascii')
            run = subprocess.run(quiet_command(cubemx, workspace, script), cwd=cubemx.parent,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, encoding='utf-8', errors='replace', timeout=120)
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f'CubeMX -q probe timed out after {exc.timeout} seconds: {cubemx}') from exc
    except OSError as exc:
        raise ValueError(f'Could not run CubeMX -q probe: {exc}') from exc
    version = re.search(r'(?m)^([0-9]+\.[0-9]+\.[0-9]+)[ \t]*\n(?:[0-9]+ )?OK[ \t]*$', run.stdout)
    if run.returncode != 0 or not version:
        tail = '\n'.join(run.stdout.splitlines()[-6:])
        raise ValueError(f'CubeMX -q is unavailable: {cubemx} did not complete the version script '
                         f'(exit {run.returncode}). Output tail:\n{tail or "(no output)"}')
    return version.group(1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', help='optional .ioc path')
    p.add_argument('--cubemx', help='optional CubeMX executable path')
    p.add_argument('--firmware', help='optional local firmware directory')
    p.add_argument('--version-events', help='optional events JSON from a checked CubeMX get version probe')
    p.add_argument('--check-quiet', action='store_true', help='start CubeMX -q and require a successful version script')
    a = p.parse_args()
    tools = {}
    for name in ('cmake', 'ninja', 'arm-none-eabi-gcc'):
        path = shutil.which(name)
        info = {'path': path, 'version': None}
        if path:
            try:
                run = subprocess.run([path, '--version'], capture_output=True, text=True, timeout=5)
                info['version'] = run.stdout.splitlines()[0] if run.returncode == 0 and run.stdout else None
            except (OSError, subprocess.TimeoutExpired, UnicodeError):
                pass
        tools[name] = info
    candidates = [shutil.which('STM32CubeMX')]
    for env in ('LOCALAPPDATA', 'PROGRAMFILES'):
        if os.environ.get(env):
            base = Path(os.environ[env])
            candidates.extend([str(base / 'Programs/STM32CubeMX/STM32CubeMX.exe'), str(base / 'STMicroelectronics/STM32Cube/STM32CubeMX/STM32CubeMX.exe')])
    discovered = next((str(Path(c).resolve()) for c in candidates if c and Path(c).is_file()), None)
    version = None
    if a.version_events:
        try:
            events = json.loads(Path(a.version_events).read_text(encoding='utf-8-sig'))
            if events.get('result') == 'passed':
                for step in events.get('steps', []):
                    if step.get('command') == 'get version' and step.get('result') == 'passed':
                        match = re.search(r'(?m)^\s*(\d+\.\d+\.\d+)\s*$', step.get('response_tail', ''))
                        if match:
                            version = match.group(1)
        except (OSError, ValueError, TypeError, AttributeError):
            pass
    result = {'platform': platform.platform(), 'python': platform.python_version(),
              'tools': tools,
              'cubemx': str(Path(a.cubemx).resolve()) if a.cubemx and Path(a.cubemx).is_file() else (discovered if not a.cubemx else None),
              'cubemx_version_from_events': version,
              'firmware': str(Path(a.firmware).resolve()) if a.firmware and Path(a.firmware).is_dir() else None,
              'ioc': str(Path(a.project).resolve()) if a.project and Path(a.project).is_file() else None,
              'limits': 'Build tools were queried with --version. CubeMX was not started; event-derived version is not tied to the detected installation. Firmware compatibility and offline isolation are unverified.'}
    failed = any((a.project and not result['ioc'], a.cubemx and not result['cubemx'], a.firmware and not result['firmware']))
    if a.check_quiet:
        result['limits'] = ('Build tools were queried with --version. The -q probe checks script execution only. '
                            'Firmware compatibility and offline isolation are unverified.')
        try:
            if not result['cubemx']:
                raise ValueError('CubeMX -q probe requires a CubeMX executable; use --cubemx to specify it')
            result['cubemx_quiet'] = {'supported': True, 'version': probe_quiet(Path(result['cubemx']))}
        except ValueError as exc:
            result['cubemx_quiet'] = {'supported': False, 'error': str(exc)}
            failed = True
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
