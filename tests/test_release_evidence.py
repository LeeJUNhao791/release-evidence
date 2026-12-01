import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
import stat

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/release-evidence/scripts/release_evidence.py'
COMMIT = 'a' * 40


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.archive = self.root / 'release.zip'
        self.make_zip()
        self.record = self.root / 'tests.json'
        self.record.write_text(json.dumps({'source_commit': COMMIT,
            'command': ['python', '-m', 'unittest'], 'exit_code': 0}), encoding='utf-8')
        self.manifest = {'schema_version': 1, 'source_commit': COMMIT,
            'artifact': {'path': 'release.zip', 'sha256': digest(self.archive),
                         'published_url': 'https://example.org/release.zip'},
            'test_records': [{'path': 'tests.json', 'sha256': digest(self.record)}],
            'smoke': {'argv': ['{python}', 'smoke.py'], 'timeout_seconds': 5}}

    def make_zip(self, name='smoke.py', content='print("smoke ok")'):
        with zipfile.ZipFile(self.archive, 'w') as archive:
            archive.writestr(name, content)

    def run_cli(self, *extra):
        (self.root / 'manifest.json').write_text(json.dumps(self.manifest), encoding='utf-8')
        return subprocess.run([sys.executable, str(SCRIPT), '--manifest',
            str(self.root / 'manifest.json'), '--expected-commit', COMMIT,
            '--output', str(self.root / 'report'), *extra], capture_output=True, text=True)

    def report(self):
        return json.loads((self.root / 'report/report.json').read_text(encoding='utf-8'))

    def test_local_only_does_not_execute_or_claim_release_verified(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = self.report()
        self.assertEqual(report['local_validation']['status'], 'verified')
        self.assertEqual(report['download']['status'], 'not_run')
        self.assertEqual(report['smoke']['status'], 'not_run')
        self.assertFalse(report['release_verified'])
        self.assertEqual(report['test_evidence']['status'], 'supplied_records_checked')

    def test_supplied_download_and_opt_in_smoke(self):
        published = self.root / 'download.zip'
        published.write_bytes(self.archive.read_bytes())
        result = self.run_cli('--published-artifact', str(published), '--run-smoke')
        self.assertEqual(result.returncode, 0, result.stderr)
        report = self.report()
        self.assertEqual(report['download']['status'], 'bytes_match')
        self.assertEqual(report['smoke']['status'], 'verified')
        self.assertEqual(report['smoke']['exit_code'], 0)
        self.assertFalse(report['release_verified'])
        self.assertTrue((self.root / 'report/smoke.log').exists())

    def test_commit_mismatch(self):
        self.manifest['source_commit'] = 'b' * 40
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertEqual(self.report()['local_validation']['status'], 'failed')

    def test_hash_mismatch(self):
        self.manifest['artifact']['sha256'] = '0' * 64
        self.assertNotEqual(self.run_cli('--run-smoke').returncode, 0)
        self.assertEqual(self.report()['smoke']['status'], 'not_run')

    def test_missing_test_evidence(self):
        self.record.unlink()
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertEqual(self.report()['test_evidence']['status'], 'failed')

    def test_nonzero_test_record(self):
        self.record.write_text(json.dumps({'source_commit': COMMIT,
            'command': ['false'], 'exit_code': 2}), encoding='utf-8')
        self.manifest['test_records'][0]['sha256'] = digest(self.record)
        self.assertNotEqual(self.run_cli().returncode, 0)

    def test_published_mismatch_withholds_smoke(self):
        published = self.root / 'download.zip'
        published.write_bytes(b'wrong')
        self.assertNotEqual(self.run_cli('--published-artifact', str(published), '--run-smoke').returncode, 0)
        self.assertEqual(self.report()['download']['status'], 'failed')
        self.assertEqual(self.report()['smoke']['status'], 'not_run')

    def test_nonzero_smoke_retained(self):
        self.make_zip(content='raise SystemExit(7)')
        self.manifest['artifact']['sha256'] = digest(self.archive)
        result = self.run_cli('--run-smoke')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.report()['smoke']['exit_code'], 7)

    def test_zip_traversal_rejected(self):
        self.make_zip('../escape.py')
        self.manifest['artifact']['sha256'] = digest(self.archive)
        self.assertNotEqual(self.run_cli('--run-smoke').returncode, 0)
        self.assertFalse((self.root / 'escape.py').exists())

    def test_existing_output_preserved(self):
        output = self.root / 'report'
        output.mkdir()
        marker = output / 'keep.txt'
        marker.write_text('keep')
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertEqual(marker.read_text(), 'keep')
        self.assertEqual(list(output.iterdir()), [marker])

    def test_test_record_commit_mismatch(self):
        value = json.loads(self.record.read_text())
        value['source_commit'] = 'b' * 40
        self.record.write_text(json.dumps(value))
        self.manifest['test_records'][0]['sha256'] = digest(self.record)
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertIn('test-record commit mismatch', self.report()['local_validation']['error'])

    def test_record_hash_mismatch(self):
        self.manifest['test_records'][0]['sha256'] = '0' * 64
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertIn('test-record SHA-256 mismatch', self.report()['local_validation']['error'])

    def test_empty_test_records(self):
        self.manifest['test_records'] = []
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertEqual(self.report()['local_validation']['status'], 'failed')

    def test_symlink_rejected(self):
        with zipfile.ZipFile(self.archive, 'w') as archive:
            entry = zipfile.ZipInfo('link')
            entry.create_system = 3
            entry.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(entry, '../outside')
        self.manifest['artifact']['sha256'] = digest(self.archive)
        self.assertNotEqual(self.run_cli('--run-smoke').returncode, 0)
        self.assertIn('symlink', self.report()['smoke']['error'])

    def test_zip_entry_cap(self):
        with zipfile.ZipFile(self.archive, 'w') as archive:
            for i in range(1001):
                archive.writestr(str(i), '')
        self.manifest['artifact']['sha256'] = digest(self.archive)
        self.assertNotEqual(self.run_cli('--run-smoke').returncode, 0)
        self.assertIn('1000', self.report()['smoke']['error'])

    def test_case_collision_rejected(self):
        with zipfile.ZipFile(self.archive, 'w') as archive:
            archive.writestr('a.py', '')
            archive.writestr('A.py', '')
        self.manifest['artifact']['sha256'] = digest(self.archive)
        self.assertNotEqual(self.run_cli('--run-smoke').returncode, 0)
        self.assertIn('colliding', self.report()['smoke']['error'])

    def test_timeout_retained(self):
        self.make_zip(content='import time; time.sleep(10)')
        self.manifest['artifact']['sha256'] = digest(self.archive)
        self.manifest['smoke']['timeout_seconds'] = 1
        self.assertNotEqual(self.run_cli('--run-smoke').returncode, 0)
        self.assertTrue(self.report()['smoke']['timed_out'])

    def test_output_limit(self):
        self.make_zip(content='print("x" * (2 * 1024 * 1024))')
        self.manifest['artifact']['sha256'] = digest(self.archive)
        self.assertNotEqual(self.run_cli('--run-smoke').returncode, 0)
        self.assertTrue(self.report()['smoke']['output_limit_exceeded'])
        self.assertLessEqual((self.root / 'report/smoke.log').stat().st_size, 1024 * 1024)

    def test_unknown_field_rejected(self):
        self.manifest['unexpected'] = True
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertEqual(self.report()['local_validation']['status'], 'failed')


if __name__ == '__main__':
    unittest.main()
