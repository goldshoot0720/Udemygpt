#!/usr/bin/env python3
"""Sign Firefox locally, hand a draft to GitHub Actions and verify its release.

    python3 scripts/publish_release.py
    python3 scripts/publish_release.py --dry-run  # local tests and signing only

Use --paths to specify the files to commit. Without it only the extension and
versioned notes are selected. Repeating the command resumes a matching draft
or verifies an existing release without modifying it.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from build_release import ROOT, verify_release


def run(command, cwd=ROOT):
    print('$', *command, flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def read(*command):
    return subprocess.check_output(command, cwd=ROOT, text=True).strip()


def run_tests():
    for test in sorted((ROOT / 'tests').glob('*.test.py')):
        run([sys.executable, str(test.relative_to(ROOT))])
    for test in sorted((ROOT / 'tests').glob('*.test.cjs')):
        run(['node', test.name], cwd=ROOT / 'tests')


def release_info(tag):
    # An API failure must stop the release, not be treated as an unused version.
    pages = json.loads(read('gh', 'api', '--paginate', '--slurp',
                            'repos/{owner}/{repo}/releases?per_page=100'))
    matches = [item for page in pages for item in page if item['tag_name'] == tag]
    if len(matches) > 1:
        raise SystemExit(f'{tag} 有多份 Release，請先確認草稿。')
    return matches[0] if matches else None


def remote_sha(ref):
    line = read('git', 'ls-remote', 'origin', ref)
    return line.partition('\t')[0]


def commit_and_push(paths, message):
    run(['git', 'add', '--', *paths])
    if read('git', 'diff', '--cached', '--name-only', '--', *paths):
        run(['git', 'commit', '--only', '-m', message, '--', *paths])
    if read('git', 'status', '--porcelain', '--', 'udemy-bilingual'):
        raise SystemExit('仍有未提交的擴充功能檔案，請核對 --paths。')
    sha = read('git', 'rev-parse', 'HEAD')
    run(['git', 'push', 'origin', 'main'])
    if remote_sha('refs/heads/main') != sha:
        raise SystemExit('遠端 main 與本機提交不一致，停止發布。')
    return sha


def prepare_draft(version, sha, notes, signed, digest):
    tag = f'v{version}'
    tag_sha = remote_sha(f'refs/tags/{tag}')
    if tag_sha and tag_sha != sha:
        raise SystemExit(f'{tag} 標籤已指向其他提交，停止上傳。')
    release = release_info(tag)
    if not release:
        run(['gh', 'release', 'create', tag, '--draft', '--target', sha,
             '--title', f'udemy-bilingual {version}', '--notes-file', str(notes), str(signed)])
        return
    if not release['draft'] or release['target_commitish'] != sha:
        raise SystemExit(f'{tag} 已發布或草稿指向不同提交，停止上傳。')
    existing = next((a for a in release['assets'] if a['name'] == signed.name), None)
    if existing is None:
        run(['gh', 'release', 'upload', tag, str(signed)])
    elif existing['state'] != 'uploaded' or existing['digest'] != f'sha256:{digest}':
        raise SystemExit('草稿的簽章檔與本機不符，保留原檔並停止發布。')


def dispatch(version, digest):
    result = read('gh', 'workflow', 'run', 'release.yml', '--ref', 'main',
                  '-f', f'version={version}', '-f', f'signed_sha256={digest}')
    print(result, flush=True)
    match = re.search(r'/actions/runs/(\d+)', result)
    if not match:
        raise SystemExit('已送出 Release 工作流程，但 gh 未回傳執行網址。請在 Actions 確認結果。')
    run(['gh', 'run', 'watch', match[1], '--exit-status', '--compact'])


def verify_public(version, digest=None, sha=None):
    tag = f'v{version}'
    release = release_info(tag)
    if not release or release['draft']:
        raise SystemExit(f'{tag} 尚未公開發布。')
    if sha and remote_sha(f'refs/tags/{tag}') != sha:
        raise SystemExit(f'{tag} 標籤與簽署時的提交不一致。')
    with tempfile.TemporaryDirectory() as tmp:
        run(['gh', 'release', 'download', tag, '--dir', tmp])
        verify_release(Path(tmp), version)
        signed = Path(tmp) / f'udemy-bilingual-firefox-{version}-signed.xpi'
        if digest and hashlib.sha256(signed.read_bytes()).hexdigest() != digest:
            raise SystemExit('發布的 XPI 與本機簽章檔不符。')
    print('已驗證發布檔案', release['html_url'])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--key-file', default='~/.config/udemy-bilingual/amo-key.txt')
    parser.add_argument('--notes', help='release notes file; defaults to releases/v版本.md')
    parser.add_argument('--message', help='commit message')
    parser.add_argument('--paths', nargs='+', help='exact paths to commit instead of the default selection')
    parser.add_argument('--skip-tests', action='store_true', help='skip local tests only')
    parser.add_argument('--dry-run', action='store_true', help='test, sign and verify without Git or GitHub writes')
    args = parser.parse_args()
    version = json.loads((ROOT / 'udemy-bilingual/manifest.json').read_text())['version']
    tag = f'v{version}'
    notes = Path(args.notes).expanduser().resolve() if args.notes else ROOT / 'releases' / f'{tag}.md'
    if not args.dry_run:
        release = release_info(tag)
        if release and not release['draft']:
            verify_public(version)
            return
        if read('git', 'branch', '--show-current') != 'main':
            raise SystemExit('請從 main 執行正式發布。')
        if not notes.is_file():
            raise SystemExit(f'找不到發布說明檔 {notes}')
    if not args.skip_tests:
        run_tests()
    run([sys.executable, '-u', 'scripts/build_release.py', '--key-file', str(Path(args.key_file).expanduser())])
    output = ROOT / 'dist' / tag
    verify_release(output, version)
    if args.dry_run:
        print(f'{tag} 已在本機驗證，未提交或發布。')
        return

    signed = output / f'udemy-bilingual-firefox-{version}-signed.xpi'
    digest = hashlib.sha256(signed.read_bytes()).hexdigest()
    paths = args.paths or ['udemy-bilingual']
    if not args.paths and notes.is_relative_to(ROOT):
        paths.append(str(notes.relative_to(ROOT)))
    sha = commit_and_push(paths, args.message or f'準備發布 udemy-bilingual {version}')
    prepare_draft(version, sha, notes, signed, digest)
    dispatch(version, digest)
    verify_public(version, digest, sha)


if __name__ == '__main__':
    main()
