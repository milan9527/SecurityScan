import asyncio
from pathlib import Path
import sys
import tempfile
import unittest
import uuid
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend import create_backend
from agents.sandbox.manifest import Manifest
from agents.sandbox.entries import LocalDir
import server


class BackendTests(unittest.TestCase):
    def test_repository_sources_are_available_to_tools(self):
        async def run():
            with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as source:
                Path(source, "README.md").write_text("repository-content")
                client, session = await create_backend(
                    image="unused", manifest=Manifest(root=root, entries={"SecurityScan": LocalDir(src=Path(source))}), exposed_ports=())
                try:
                    result = await session.exec("cat SecurityScan/README.md")
                    self.assertEqual(result.stdout, b"repository-content")
                    self.assertEqual(result.exit_code, 0)
                finally:
                    await client.delete(session)
        asyncio.run(run())

    def test_real_local_exec_and_cleanup(self):
        async def run():
            with tempfile.TemporaryDirectory() as root:
                client, session = await create_backend(
                    image='unused', manifest=Manifest(root=root), exposed_ports=(48080,))
                try:
                    result = await session.exec('printf microvm-ok')
                    self.assertEqual(result.stdout, b'microvm-ok')
                    self.assertEqual(result.exit_code, 0)
                finally:
                    await client.delete(session)
        asyncio.run(run())


class JobTests(unittest.TestCase):
    def test_reject_local_target_before_launch(self):
        with self.assertRaises(ValueError):
            server.ScanJob().dispatch({'request_id': str(uuid.uuid4()), 'targets': ['/etc/passwd']})

    def test_idempotency_and_one_scan_per_session(self):
        with tempfile.TemporaryDirectory() as root, patch.object(server, 'ROOT', Path(root)), patch.object(server.subprocess, 'Popen') as spawn, patch.object(server.threading, 'Thread'):
            job = server.ScanJob()
            request = {'request_id': str(uuid.uuid4()), 'targets': ['https://example.com']}
            first = job.dispatch(request)
            self.assertEqual(job.dispatch(request), first)
            self.assertEqual(spawn.call_count, 1)
            with self.assertRaises(ValueError):
                job.dispatch(dict(request, request_id=str(uuid.uuid4())))

    def test_findings_exit_is_completed(self):
        with tempfile.TemporaryDirectory() as root, patch.object(server, 'ROOT', Path(root)), patch.dict(server.os.environ, {}, clear=True):
            job = server.ScanJob()
            job.process = Mock()
            job.process.wait.return_value = 2
            job.state = {'status': 'running', 'request_id': str(uuid.uuid4())}
            job.watch(60)
            self.assertEqual(job.state['status'], 'completed')
            self.assertFalse(job.state['persisted'])

    def test_cancelled_scan_remains_cancelled(self):
        job = server.ScanJob()
        job.process = Mock()
        job.process.wait.return_value = -9
        job.state = {'status': 'cancelling', 'request_id': str(uuid.uuid4())}
        with patch.dict(server.os.environ, {}, clear=True):
            job.watch(60)
        self.assertEqual(job.state['status'], 'cancelled')

    def test_timeout_terminates_then_exports(self):
        job = server.ScanJob()
        job.process = Mock()
        job.process.wait.side_effect = [server.subprocess.TimeoutExpired('scan', 60), -9]
        job.state = {'status': 'running', 'request_id': str(uuid.uuid4())}
        with patch.object(job, 'terminate') as terminate, patch.dict(server.os.environ, {}, clear=True):
            job.watch(60)
        terminate.assert_called_once()
        self.assertEqual(job.state['status'], 'timed_out')

    def test_export_excludes_state_and_symlinks(self):
        with tempfile.TemporaryDirectory() as root, patch.object(server, 'ROOT', Path(root)):
            reports = Path(root) / 'strix_runs' / 'scan'
            (reports / '.state').mkdir(parents=True)
            (reports / 'report.md').write_text('report')
            (reports / '.state' / 'private.json').write_text('private')
            (reports / 'link').symlink_to(reports / 'report.md')
            job = server.ScanJob()
            job.process = Mock()
            job.process.wait.return_value = 0
            job.state = {'status': 'running', 'request_id': str(uuid.uuid4())}
            with patch.dict(server.os.environ, {'REPORT_BUCKET': 'reports'}, clear=True), patch('boto3.client') as client:
                job.watch(60)
            client.return_value.upload_file.assert_called_once()
            self.assertTrue(job.state['persisted'])
            self.assertTrue(job.state['artifacts'][0].endswith('/report.md'))


if __name__ == '__main__':
    unittest.main()
