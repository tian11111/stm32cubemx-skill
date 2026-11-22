import sys
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import doctor


class QuietProbeTests(unittest.TestCase):
    def test_checks_script_response_from_selected_installation(self):
        cubemx = Path('installation/STM32CubeMX.exe').resolve()

        def run(argv, **kwargs):
            self.assertEqual(kwargs['cwd'], cubemx.parent)
            if sys.platform == 'win32':
                self.assertIn('-DMX_UPDATER_SKIP_UPDATE=1', argv[:argv.index('-jar')])
            self.assertEqual(argv[-2], '-q')
            self.assertEqual(Path(argv[-1]).read_text(encoding='ascii'), 'get version\nexit\n')
            return CompletedProcess(argv, 0, 'get version\n6.18.1\nOK\nexit\nBye bye\n')

        with mock.patch.object(doctor.Path, 'is_file', return_value=True):
            with mock.patch.object(doctor.subprocess, 'run', side_effect=run):
                self.assertEqual(doctor.probe_quiet(cubemx), '6.18.1')

    def test_zero_exit_with_no_version_does_not_confirm_support(self):
        run = CompletedProcess([], 0, 'Unrecognized option: -q\n')
        with mock.patch.object(doctor.Path, 'is_file', return_value=True):
            with mock.patch.object(doctor.subprocess, 'run', return_value=run):
                with self.assertRaisesRegex(ValueError, 'CubeMX -q is unavailable'):
                    doctor.probe_quiet(Path('STM32CubeMX.exe').resolve())
