"""Exercise the local-to-Actions handoff without modifying Git, AMO or GitHub."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import publish_release as publisher


class PublishReleaseTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.version = '2.0.1'
        self.sha = 'a' * 40
        self.notes = root / 'releases/v2.0.1.md'
        self.notes.parent.mkdir()
        self.notes.write_text('Release notes')
        self.signed = root / 'dist/v2.0.1/udemy-bilingual-firefox-2.0.1-signed.xpi'
        self.signed.parent.mkdir(parents=True)
        self.signed.write_bytes(b'local XPI')
        self.digest = hashlib.sha256(self.signed.read_bytes()).hexdigest()
        manifest = root / 'udemy-bilingual/manifest.json'
        manifest.parent.mkdir()
        manifest.write_text(json.dumps({'version': self.version}))
        for patch in [mock.patch.object(publisher, 'ROOT', root),
                      mock.patch.object(sys, 'argv', ['publish_release.py', '--skip-tests'])]:
            patch.start()
            self.addCleanup(patch.stop)
        for name in ['run', 'read', 'verify_release', 'release_info', 'remote_sha']:
            patch = mock.patch.object(publisher, name)
            setattr(self, name, patch.start())
            self.addCleanup(patch.stop)
        self.read.side_effect = ['main', '', '', self.sha, 'https://github.com/owner/repo/actions/runs/123']
        self.remote_sha.side_effect = [self.sha, '', self.sha]
        self.release_info.return_value = None
        self.draft = {'draft': True, 'target_commitish': self.sha, 'assets': []}

    def test_sign_then_draft_dispatch_watch_and_verify(self):
        self.release_info.side_effect = [None, None, {'draft': False, 'html_url': 'published'}]
        def download(command):
            if command[:3] == ['gh', 'release', 'download']:
                (Path(command[-1]) / self.signed.name).write_bytes(self.signed.read_bytes())
        self.run.side_effect = download
        publisher.main()
        commands = [call.args[0] for call in self.run.call_args_list]
        build, stage, push, draft, watch, download_command = commands
        self.assertIn('scripts/build_release.py', build)
        self.assertEqual(stage[:3], ['git', 'add', '--'])
        self.assertEqual(push, ['git', 'push', 'origin', 'main'])
        self.assertEqual(draft, ['gh', 'release', 'create', 'v2.0.1', '--draft', '--target', self.sha,
                                 '--title', 'udemy-bilingual 2.0.1', '--notes-file', str(self.notes), str(self.signed)])
        self.read.assert_called_with('gh', 'workflow', 'run', 'release.yml', '--ref', 'main',
                                     '-f', 'version=2.0.1', '-f', f'signed_sha256={self.digest}')
        self.assertEqual(watch[:5], ['gh', 'run', 'watch', '123', '--exit-status'])
        self.assertEqual(download_command[:4], ['gh', 'release', 'download', 'v2.0.1'])
        self.assertEqual(self.verify_release.call_count, 2)

    def test_failed_build_never_pushes_or_dispatches(self):
        self.run.side_effect = subprocess.CalledProcessError(1, 'build')
        with self.assertRaises(subprocess.CalledProcessError):
            publisher.main()
        self.run.assert_called_once()
        self.read.assert_called_once_with('git', 'branch', '--show-current')

    def test_published_version_is_read_only(self):
        self.release_info.return_value = {'draft': False, 'html_url': 'published'}
        publisher.main()
        self.read.assert_not_called()
        self.run.assert_called_once()
        self.assertEqual(self.run.call_args.args[0][:3], ['gh', 'release', 'download'])

    def test_draft_resumes_without_clobbering_signature(self):
        self.remote_sha.side_effect = None
        self.remote_sha.return_value = ''
        self.release_info.return_value = self.draft
        args = (self.version, self.sha, self.notes, self.signed, self.digest)
        publisher.prepare_draft(*args)
        self.run.assert_called_once_with(['gh', 'release', 'upload', 'v2.0.1', str(self.signed)])
        self.draft['assets'] = [{'name': self.signed.name, 'state': 'uploaded', 'digest': 'sha256:' + self.digest}]
        publisher.prepare_draft(*args)
        self.draft['assets'][0]['digest'] = 'sha256:bad'
        with self.assertRaisesRegex(SystemExit, '簽章檔'):
            publisher.prepare_draft(*args)
        self.draft['target_commitish'] = 'b' * 40
        with self.assertRaisesRegex(SystemExit, '提交'):
            publisher.prepare_draft(*args)
        self.run.assert_called_once()


if __name__ == '__main__':
    main()
