import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import sys
from unittest import TestCase, mock
from zipfile import ZipFile

root = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('build_extensions', root / 'scripts/build_extensions.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
with tempfile.TemporaryDirectory() as temp:
    output = Path(temp)
    assets = builder.build(output)
    original = {path.name: path.read_bytes() for path in assets}
    builder.build(output)
    assert all(path.read_bytes() == original[path.name] for path in assets)
    for browser in ('firefox', 'chrome', 'edge', 'safari'):
        manifest, expected = builder.package_files(browser)
        suffix = 'safari-source' if browser == 'safari' else browser
        with ZipFile(output / f'udemy-bilingual-{suffix}-{manifest["version"]}.zip') as package:
            assert set(package.namelist()) == set(expected)
            assert all(package.read(name) == data for name, data in expected.items())
            assert package.testzip() is None
            assert manifest['manifest_version'] == 3
            assert manifest['permissions'] == ['storage']
            for script in manifest['content_scripts'][0]['js']:
                assert script in package.namelist()
            if browser == 'firefox':
                assert manifest['background']['scripts'] == ['courses.js', 'background.js']
                assert manifest['browser_specific_settings']['gecko']['id'] == 'udemy-bilingual@local.personal'
                assert 'chrome-compat.js' not in package.namelist()
            else:
                assert 'browser_specific_settings' not in manifest
                worker = manifest['background']['service_worker']
                assert worker in package.namelist()
                if browser in ('chrome', 'edge'):
                    assert manifest['content_scripts'][0]['js'][0] == 'chrome-compat.js'
                    assert package.read('export.html').index(b'chrome-compat.js') < package.read('export.html').index(b'export.js')
                else:
                    assert 'SAFARI.md' in package.namelist()
                    assert 'convert-safari.sh' in package.namelist()
            assert not any(name.startswith('data/') or name.endswith(('.mp4', '.m4a', '.pem', '.key')) for name in package.namelist())
    firefox_manifest, firefox_expected = builder.package_files('firefox')
    xpi = output / f'udemy-bilingual-firefox-{firefox_manifest["version"]}-UNSIGNED-DO-NOT-INSTALL.xpi'
    assert xpi.exists()
    with ZipFile(xpi) as package:
        assert set(package.namelist()) == set(firefox_expected)
        assert all(package.read(name) == data for name, data in firefox_expected.items())
        assert package.testzip() is None
        assert json.loads(package.read('manifest.json')) == firefox_manifest
        # Nothing that could pass as a Mozilla signature may ship in the package.
        assert not any(name.startswith('META-INF') or name.endswith(('.rsa', '.sf', '.pem', '.key')) for name in package.namelist())
    assert xpi.read_bytes() == (output / f'udemy-bilingual-firefox-{firefox_manifest["version"]}.zip').read_bytes()
    sys.path.insert(0, str(root / 'scripts'))
    import build_release
    checks = TestCase()
    with checks.assertRaisesRegex(ValueError, '缺少 Mozilla 簽章'):
        build_release.verify_xpi_pair(xpi, xpi)
    signed = output / 'fixture.xpi'
    # These fixture entries exercise archive comparison only. Firefox validates real signatures.
    signatures = {name: b'fixture' for name in ('META-INF/mozilla.rsa', 'META-INF/mozilla.sf', 'META-INF/manifest.mf')}
    fixture = {**firefox_expected, **signatures, 'manifest.json': json.dumps(firefox_manifest).encode()}
    builder.write_archive(signed, fixture, firefox_manifest)
    build_release.verify_xpi_pair(xpi, signed)
    fixture['content.js'] += b'// different build'
    builder.write_archive(signed, fixture, firefox_manifest)
    with checks.assertRaisesRegex(ValueError, 'content.js'):
        build_release.verify_xpi_pair(xpi, signed)
    with mock.patch.object(sys, 'argv', ['build_release.py', '--output', str(output)]), \
         mock.patch.object(build_release, 'read_credentials', return_value=(None, None)), \
         mock.patch.object(build_release, 'build'), \
         checks.assertRaisesRegex(SystemExit, '發行未完成'):
        build_release.main()
    for line in (output / 'SHA256SUMS.txt').read_text().splitlines():
        checksum, name = line.split('  ')
        assert hashlib.sha256((output / name).read_bytes()).hexdigest() == checksum
    # A locally signed release must be verifiable on a runner with no AMO key.
    version = firefox_manifest['version']
    signed.unlink()
    release_xpi = output / f'udemy-bilingual-firefox-{version}-signed.xpi'
    builder.write_archive(release_xpi, {**firefox_expected, **signatures, 'META-INF/mozilla.rsa': b''}, firefox_manifest)
    with checks.assertRaisesRegex(ValueError, '缺少 Mozilla 簽章'):
        build_release.verify_xpi_pair(xpi, release_xpi)
    builder.write_archive(release_xpi, {**firefox_expected, **signatures}, firefox_manifest)
    signed_hash = hashlib.sha256(release_xpi.read_bytes()).hexdigest()
    with mock.patch.object(build_release, 'read_credentials', side_effect=AssertionError('AMO access')), \
         mock.patch.object(build_release, 'sign', side_effect=AssertionError('AMO signing')):
        command = ['build_release.py', '--output', str(output), '--signed-sha256']
        with mock.patch.object(sys, 'argv', [*command, '0' * 64]), checks.assertRaisesRegex(SystemExit, 'SHA-256'):
            build_release.main()
        with mock.patch.object(sys, 'argv', [*command, signed_hash]):
            checks.assertEqual(build_release.main(), 0)
        checks.assertEqual(hashlib.sha256(release_xpi.read_bytes()).hexdigest(), signed_hash)
    sums = output / 'SHA256SUMS.txt'
    good_sums = sums.read_bytes()
    with mock.patch.object(sys, 'argv', ['build_release.py', '--verify-only', '--output', str(output)]), \
         mock.patch.object(build_release, 'read_credentials', side_effect=AssertionError('AMO access')), \
         mock.patch.object(build_release, 'build', side_effect=AssertionError('rebuild')):
        checks.assertEqual(build_release.main(), 0)
    checks.assertEqual(sums.read_bytes(), good_sums)
    sums.write_bytes(good_sums.replace(b'INSTALL.md', b'unknown.md'))
    with checks.assertRaisesRegex(ValueError, 'SHA256SUMS'):
        build_release.verify_release(output, version)
    sums.write_bytes(good_sums)
    (output / 'INSTALL.md').write_bytes(b'bad download')
    with checks.assertRaisesRegex(ValueError, 'SHA256SUMS'):
        build_release.verify_release(output, version)
    (output / 'INSTALL.md').write_bytes(original['INSTALL.md'])
    firefox_zip = output / f'udemy-bilingual-firefox-{version}.zip'
    firefox_zip.write_bytes(b'wrong ZIP')
    build_release.write_checksums(output)
    with checks.assertRaisesRegex(ValueError, 'ZIP'):
        build_release.verify_release(output, version)
    firefox_zip.write_bytes(original[firefox_zip.name])
    sums.write_bytes(good_sums)
    with mock.patch.object(build_release, 'package_files', return_value=(firefox_manifest, {})), \
         checks.assertRaisesRegex(ValueError, '原始碼'):
        build_release.verify_release(output, version)
    release_xpi.unlink()
    with checks.assertRaisesRegex(ValueError, 'signed.xpi'):
        build_release.verify_release(output, version)
print('PASS: Reproducible browser packages, offline XPI reuse, release verification and SHA-256 checksums.')
