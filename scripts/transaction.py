#!/usr/bin/env python3
"""Copy a project to a new workspace and compare it with an immutable baseline."""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def scan(root):
    if not root.is_dir():
        raise ValueError('directory missing: ' + str(root))
    if root.is_symlink() or getattr(root.lstat(), 'st_file_attributes', 0) & 0x400:
        raise ValueError('links or reparse points are unsupported: ' + str(root))
    files = {}
    def fail(error):
        raise error
    for current, dirs, names in os.walk(root, followlinks=False, onerror=fail):
        for name in dirs + names:
            path = Path(current) / name
            if path.is_symlink() or getattr(path.lstat(), 'st_file_attributes', 0) & 0x400:
                raise ValueError('links or reparse points are unsupported: ' + str(path))
        for name in names:
            path = Path(current) / name
            if not path.is_file():
                raise ValueError('non-regular file unsupported: ' + str(path))
            files[path.relative_to(root).as_posix()] = digest(path)
    return files


def create(source, workspace):
    source = source.resolve(strict=True)
    if not source.is_dir():
        raise ValueError('source must be a directory')
    workspace = workspace.resolve()
    if workspace.exists() or source in workspace.parents or workspace in source.parents:
        raise ValueError('workspace must be a new, separate directory')
    before = scan(source)
    # A partially created workspace is deliberately retained for inspection on error.
    workspace.mkdir(parents=False)
    shutil.copytree(source, workspace / 'baseline', symlinks=False)
    shutil.copytree(source, workspace / 'working', symlinks=False)
    if before != scan(source) or before != scan(workspace / 'baseline') or before != scan(workspace / 'working'):
        raise ValueError('source changed during copy; discard workspace after review')
    (workspace / 'manifest.json').write_text(json.dumps(before, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'result': 'pass', 'workspace': str(workspace), 'files': len(before)}


def compare(workspace):
    root = workspace.resolve(strict=True)
    recorded = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    if scan(root / 'baseline') != recorded:
        raise ValueError('baseline changed since snapshot')
    new = scan(root / 'working')
    return {'result': 'pass', 'added': sorted(new.keys() - recorded.keys()),
            'deleted': sorted(recorded.keys() - new.keys()),
            'modified': sorted(k for k in new.keys() & recorded.keys() if new[k] != recorded[k]),
            'limits': 'No files are applied or restored to the original project.'}


def restore(workspace, destination):
    root = workspace.resolve(strict=True)
    recorded = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    if scan(root / 'baseline') != recorded:
        raise ValueError('baseline changed since snapshot')
    destination = destination.resolve()
    if destination.exists() or root in destination.parents or destination in root.parents:
        raise ValueError('restore destination must be a new, separate directory')
    shutil.copytree(root / 'baseline', destination, symlinks=False)
    if scan(destination) != recorded:
        raise ValueError('restored copy differs from baseline; inspect destination')
    return {'result': 'pass', 'destination': str(destination), 'limits': 'Restored to a new directory only; original project was not modified.'}


def repair_linker_comment(workspace, filename):
    root = workspace.resolve(strict=True)
    relative = Path(filename)
    if relative.is_absolute() or relative.drive or '..' in relative.parts or relative.suffix.lower() != '.ld':
        raise ValueError('linker script must be a relative .ld path inside the project')
    if relative.as_posix() not in compare(root)['modified']:
        raise ValueError(f'expected a generated linker script changed from the baseline: {filename}')
    target = root / 'working' / relative
    original = (root / 'baseline' / relative).read_bytes()
    generated = target.read_bytes()
    before = original.splitlines(keepends=True)
    after = generated.splitlines(keepends=True)
    differences = [index for index, pair in enumerate(zip(before, after)) if pair[0] != pair[1]]
    if len(before) != len(after) or len(differences) != 1:
        raise ValueError(f'linker changes exceed the known stack comment truncation: {filename}')

    line = differences[0]
    assignment, marker, original_comment = before[line].partition(b'/*')
    if (not re.fullmatch(rb'[ \t]*_Min_Stack_Size[ \t]*=[ \t]*(?:0[xX][0-9a-fA-F]+|[0-9]+)[ \t]*;[ \t]*',
                         assignment)
            or not marker or not original_comment.startswith(b' required amount of stack')
            or b'*/' in original_comment
            or line + 1 >= len(before) or not before[line + 1].rstrip().endswith(b'*/')
            or after[line].rstrip(b'\r\n') != assignment + b'/* required amount of stack */'):
        raise ValueError(f'linker change does not match the known stack comment truncation: {filename}:{line + 1}')

    backup = root / (relative.name + '.before-repair')
    with backup.open('xb') as output:
        output.write(generated)
    output = tempfile.NamedTemporaryFile(dir=target.parent, delete=False)
    replacement = Path(output.name)
    try:
        with output:
            output.write(original)
        os.replace(replacement, target)
    finally:
        replacement.unlink(missing_ok=True)
    return {'result': 'pass', 'file': str(target), 'backup': str(backup), 'line': line + 1}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    create_p = sub.add_parser('create')
    create_p.add_argument('--source', required=True)
    create_p.add_argument('--workspace', required=True)
    diff_p = sub.add_parser('diff')
    diff_p.add_argument('--workspace', required=True)
    restore_p = sub.add_parser('restore')
    restore_p.add_argument('--workspace', required=True)
    restore_p.add_argument('--destination', required=True)
    repair_p = sub.add_parser('repair-linker-comment', help='restore a proven truncated stack comment in working')
    repair_p.add_argument('--workspace', required=True)
    repair_p.add_argument('--file', required=True, help='relative linker script path')
    args = p.parse_args()
    try:
        if args.action == 'create':
            out = create(Path(args.source), Path(args.workspace))
        elif args.action == 'diff':
            out = compare(Path(args.workspace))
        elif args.action == 'restore':
            out = restore(Path(args.workspace), Path(args.destination))
        else:
            out = repair_linker_comment(Path(args.workspace), args.file)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        out = {'result': 'error', 'error': str(exc)}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out['result'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
