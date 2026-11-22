import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from quiet_fixture import restore_system_sources


class SystemSourceRecoveryTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.project = self.root / 'FixedF103Patched'
        self.src = self.project / 'Src'
        self.src.mkdir(parents=True)
        self.cubemx = self.root / 'STM32CubeMX.exe'
        self.templates = {'syscalls.c': b'syscalls template', 'sysmem.c': b'sysmem template'}
        with ZipFile(self.cubemx, 'w') as archive:
            for name, content in self.templates.items():
                archive.writestr(f'templates/{name}', content)

    def copy_failure(self, name):
        return ('FileStreamsReadnWrite: java.io.FileNotFoundException: '
                f'{self.project}{os.sep}{self.src / name} (Invalid path)')

    def test_restores_exact_templates_after_known_duplicate_path_errors(self):
        transcript = '\n'.join(self.copy_failure(name) for name in self.templates)
        with mock.patch('quiet_fixture.os.name', 'nt'):
            restored = restore_system_sources(self.cubemx, self.project, '6.18.1',
                                              transcript, self.root / 'cubemx.log')
        self.assertEqual(restored, list(self.templates))
        for name, content in self.templates.items():
            self.assertEqual((self.src / name).read_bytes(), content)

    def test_unrelated_missing_file_error_stops_before_restoring_anything(self):
        transcript = self.copy_failure('sysmem.c') + '\n' + self.copy_failure('gpio.c')
        with mock.patch('quiet_fixture.os.name', 'nt'):
            with self.assertRaisesRegex(ValueError, 'reported a generation error'):
                restore_system_sources(self.cubemx, self.project, '6.18.1',
                                       transcript, self.root / 'cubemx.log')
        self.assertEqual(list(self.src.iterdir()), [])
