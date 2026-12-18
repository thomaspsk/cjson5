"""Release gates: complete artifacts, metadata, provenance and index hashes."""
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools import check_release as release


VERSION = release.project_version()
COMMIT = 'a' * 40
PLATFORMS = ('manylinux_2_28_x86_64', 'manylinux_2_28_aarch64',
             'macosx_11_0_x86_64', 'macosx_11_0_arm64', 'win_amd64')


def metadata(version=VERSION):
    return (f'Metadata-Version: 2.4\nName: cjson5\nVersion: {version}\n'
            f'Requires-Python: >=3.11\nLicense-Expression: {release.LICENSE}\n\n').encode()


def write_wheel(path, *, data=None, native=True):
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr(f'cjson5-{VERSION}.dist-info/METADATA', data or metadata())
        archive.writestr(f'cjson5-{VERSION}.dist-info/WHEEL', 'Root-Is-Purelib: false\n')
        for name in ('__init__.py', '_async.py', '_encoder.py', '__init__.pyi', 'py.typed'):
            archive.writestr('cjson5/' + name, '')
        if native:
            archive.writestr('cjson5/_core.so', b'native placeholder for archive validation')
        for license in ('LICENSE', 'UNICODE-LICENSE.txt'):
            archive.writestr(f'cjson5-{VERSION}.dist-info/licenses/{license}', 'notice')


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='cjson5-release-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.dist = self.root / 'dist'
        self.dist.mkdir()
        with tarfile.open(self.dist / f'cjson5-{VERSION}.tar.gz', 'w:gz') as archive:
            data = metadata()
            member = tarfile.TarInfo(f'cjson5-{VERSION}/PKG-INFO')
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
        for python in release.PYTHONS:
            for platform in PLATFORMS:
                write_wheel(self.dist / f'cjson5-{VERSION}-{python}-{python}-{platform}.whl')
        self.wheel = self.dist / f'cjson5-{VERSION}-cp312-cp312-win_amd64.whl'

    def test_complete_matrix_and_hashes(self):
        hashes = release.validate_artifacts(self.dist, VERSION)
        self.assertEqual(26, len(hashes))
        self.assertTrue(all(len(digest) == 64 for digest in hashes.values()))

    def test_incomplete_matrix_and_extra_files_rejected(self):
        extra = self.dist / 'unexpected.txt'
        extra.write_text('not a release file')
        with self.assertRaisesRegex(ValueError, 'only wheel files'):
            release.validate_artifacts(self.dist, VERSION)
        extra.unlink()
        self.wheel.unlink()
        with self.assertRaisesRegex(ValueError, 'Incomplete wheel matrix'):
            release.validate_artifacts(self.dist, VERSION)

    def test_python315_required_on_every_platform(self):
        for platform in PLATFORMS:
            with self.subTest(platform=platform):
                wheel = self.dist / f'cjson5-{VERSION}-cp315-cp315-{platform}.whl'
                wheel.unlink()
                with self.assertRaisesRegex(ValueError, 'Incomplete wheel matrix.*cp315'):
                    release.validate_artifacts(self.dist, VERSION)
                write_wheel(wheel)

    def test_archive_paths_types_and_collisions(self):
        for name in ('unexpected.pth', 'cjson5/../other', 'cjson5/a\\b', 'cjson5/AUX:stream',
                     'cjson5/__INIT__.py'):
            with self.subTest(name=name):
                write_wheel(self.wheel)
                # ZipInfo normalizes backslashes on Windows at construction.
                # Preserve the exact invalid name in the archive on every OS.
                entry = zipfile.ZipInfo(name)
                entry.filename = name
                with zipfile.ZipFile(self.wheel, 'a') as archive:
                    archive.writestr(entry, '')
                with zipfile.ZipFile(self.wheel) as archive:
                    self.assertEqual(name, archive.infolist()[-1].orig_filename)
                with self.assertRaisesRegex(ValueError, 'archive path'):
                    release.validate_artifacts(self.dist, VERSION)
        write_wheel(self.wheel)
        link = zipfile.ZipInfo('cjson5/link')
        link.external_attr = 0o120777 << 16
        with zipfile.ZipFile(self.wheel, 'a') as archive:
            archive.writestr(link, 'py.typed')
        with self.assertRaisesRegex(ValueError, 'wheel member type'):
            release.validate_artifacts(self.dist, VERSION)
        with tarfile.open(self.dist / f'cjson5-{VERSION}.tar.gz', 'w:gz') as archive:
            member = tarfile.TarInfo(f'cjson5-{VERSION}/PKG-INFO')
            member.type = tarfile.SYMTYPE
            member.linkname = 'metadata'
            archive.addfile(member)
        with self.assertRaisesRegex(ValueError, 'sdist member type'):
            release.validate_artifacts(self.dist, VERSION)

    def test_mixed_version_dependency_and_missing_extension_rejected(self):
        for data in (metadata('9.9.9'), metadata().replace(b'\n\n', b'\nRequires-Dist: extra\n\n'),
                     metadata().replace(release.LICENSE.encode(), b'MIT')):
            with self.subTest(metadata=data):
                write_wheel(self.wheel, data=data)
                with self.assertRaises(ValueError):
                    release.validate_artifacts(self.dist, VERSION)
        write_wheel(self.wheel, native=False)
        with self.assertRaisesRegex(ValueError, 'Missing native extension'):
            release.validate_artifacts(self.dist, VERSION)

    def test_unsupported_runtimes_and_platforms_rejected(self):
        for tags in ('cp314t-cp314t-win_amd64', 'cp315t-cp315t-win_amd64',
                     'cp316-cp316-win_amd64', 'pp311-pypy311-win_amd64',
                     'cp312-abi3-win_amd64', 'cp312-cp312-linux_x86_64',
                     'cp312-cp312-musllinux_1_2_x86_64', 'cp312-cp312-win32'):
            with self.subTest(tags=tags), self.assertRaises(ValueError):
                release.wheel_target(f'cjson5-{VERSION}-{tags}.whl', VERSION)

    def test_duplicate_target_rejected(self):
        path = self.dist / f'cjson5-{VERSION}-cp312-cp312-win_amd64.win_amd64.whl'
        write_wheel(path)
        with self.assertRaisesRegex(ValueError, 'Duplicate wheel target'):
            release.validate_artifacts(self.dist, VERSION)

    def test_auditwheel_compatible_tags_keep_required_baseline(self):
        for architecture in ('x86_64', 'aarch64'):
            for tags in (f'manylinux_2_24_{architecture}.manylinux_2_28_{architecture}',
                         f'manylinux_2_17_{architecture}.manylinux2014_{architecture}.manylinux_2_28_{architecture}'):
                with self.subTest(tags=tags):
                    self.assertEqual(('cp312', f'manylinux_{architecture}'),
                                     release.wheel_target(f'cjson5-{VERSION}-cp312-cp312-{tags}.whl', VERSION))
        for tags in ('manylinux_2_24_x86_64',
                     'manylinux_2_28_x86_64.manylinux_2_34_x86_64',
                     'manylinux_2_28_x86_64.manylinux_2_24_aarch64'):
            with self.subTest(tags=tags), self.assertRaises(ValueError):
                release.wheel_target(f'cjson5-{VERSION}-cp312-cp312-{tags}.whl', VERSION)
        original = self.dist / f'cjson5-{VERSION}-cp312-cp312-manylinux_2_28_x86_64.whl'
        original.rename(self.dist / f'cjson5-{VERSION}-cp312-cp312-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl')
        self.assertEqual(26, len(release.validate_artifacts(self.dist, VERSION)))

    def test_build_identity_and_event(self):
        run = {'conclusion': 'success', 'path': '.github/workflows/wheels.yml',
               'event': 'workflow_dispatch', 'head_sha': COMMIT,
               'repository': {'full_name': 'thomaspsk/cjson5'}}
        release.check_build_run(run, COMMIT, 'thomaspsk/cjson5')
        for key, value in (('conclusion', 'failure'), ('path', '.github/workflows/other.yml'),
                           ('path', '.github/workflows/ci.yml'),
                           ('event', 'pull_request'), ('event', 'pull_request_target'),
                           ('head_sha', 'b' * 40), ('repository', {'full_name': 'other/cjson5'})):
            changed = copy.deepcopy(run)
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                release.check_build_run(changed, COMMIT, 'thomaspsk/cjson5')

    def test_manifest_roundtrip_tampering_and_tag_mismatch(self):
        tool = Path(release.__file__).resolve()
        manifest = self.root / 'manifest.json'
        command = [sys.executable, str(tool), str(self.dist), '--commit', COMMIT]
        subprocess.run(command + ['--write-manifest', str(manifest)], check=True, capture_output=True)
        subprocess.run(command + ['--manifest', str(manifest), '--tag', f'v{VERSION}'],
                       check=True, capture_output=True)
        for tag in ('main', 'v9.9.9'):
            result = subprocess.run(command + ['--tag', tag], capture_output=True)
            self.assertNotEqual(0, result.returncode)
        # A structurally valid wheel with changed bytes must still fail promotion.
        with zipfile.ZipFile(self.wheel, 'a') as archive:
            archive.writestr('cjson5/changed.txt', 'changed after review')
        result = subprocess.run(command + ['--manifest', str(manifest)], capture_output=True)
        self.assertNotEqual(0, result.returncode)
        self.assertIn(b'differ from the build manifest', result.stderr)

    def test_select_one_available_artifact_from_verified_build(self):
        run = {'id': 12, 'conclusion': 'success', 'path': '.github/workflows/wheels.yml',
               'event': 'push', 'head_sha': COMMIT, 'repository': {'full_name': 'owner/repo'}}
        artifact = {'id': 34, 'workflow_run': {'id': 12}, 'expired': False,
                    'name': 'release-distributions'}
        listing = {'total_count': 1, 'artifacts': [artifact]}
        run_path = self.root / 'run.json'
        listing_path = self.root / 'artifacts.json'
        run_path.write_text(json.dumps(run))
        listing_path.write_text(json.dumps(listing))
        command = [sys.executable, '-I', release.__file__, '--print-artifact-id', str(listing_path),
                   '--build-run', str(run_path), '--tag', f'v{VERSION}', '--commit', COMMIT,
                   '--repository', 'owner/repo']
        self.assertEqual(b'34', subprocess.check_output(command).strip())
        run_path.write_text(json.dumps(dict(run, event='pull_request')))
        result = subprocess.run(command, capture_output=True)
        self.assertNotEqual(0, result.returncode)
        self.assertEqual(b'', result.stdout)
        for change in (dict(id=True), dict(id=0), dict(name='preview'), dict(expired=True),
                       dict(workflow_run={'id': 99})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                release.release_artifact_id(dict(listing, artifacts=[artifact | change]), run)
        for artifacts in ([], [artifact, artifact]):
            with self.assertRaises(ValueError):
                release.release_artifact_id(dict(total_count=len(artifacts), artifacts=artifacts), run)

    def test_testpypi_exact_files_and_hashes(self):
        manifest = {'version': VERSION, 'sha256': {'a.whl': 'abc', 'source.tar.gz': 'def'}}
        entries = [{'filename': name, 'digests': {'sha256': digest}}
                   for name, digest in manifest['sha256'].items()]

        def response(data):
            return io.BytesIO(json.dumps({'urls': data}).encode())

        with patch.object(release, 'urlopen', return_value=response(entries)) as open_url:
            release.check_testpypi(manifest)
            self.assertIn(f'/cjson5/{VERSION}/json', open_url.call_args.args[0])
        for invalid in (entries[:-1], entries + [{'filename': 'extra', 'digests': {'sha256': 'x'}}],
                        [{'filename': 'a.whl', 'digests': {'sha256': 'wrong'}}, entries[1]]):
            with self.subTest(entries=invalid):
                with patch.object(release, 'urlopen', return_value=response(invalid)):
                    with self.assertRaisesRegex(ValueError, 'TestPyPI files differ'):
                        release.check_testpypi(manifest)


if __name__ == '__main__':
    unittest.main()
