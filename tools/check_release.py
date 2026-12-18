"""Validate release artifacts and their provenance before upload (stdlib only)."""
import argparse
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import re
import stat
import tarfile
import tomllib
from urllib.request import urlopen
import zipfile


PYTHONS = {'cp311', 'cp312', 'cp313', 'cp314', 'cp315'}
PLATFORMS = {'manylinux_x86_64', 'manylinux_aarch64',
             'macosx_x86_64', 'macosx_arm64', 'win_amd64'}
LICENSE = 'CC0-1.0 AND Unicode-3.0'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def project_version():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8'))['project']
    version = project['version']
    require(re.fullmatch(r'\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?', version),
            f'Expected a release or prerelease version, got {version!r}')
    return version


def check_metadata(data, version):
    metadata = BytesParser().parsebytes(data)
    for field, expected in (('Name', 'cjson5'), ('Version', version),
                            ('Requires-Python', '>=3.11'), ('License-Expression', LICENSE)):
        require(metadata.get_all(field) == [expected], f'Unexpected {field} metadata')
    require(not metadata.get_all('Requires-Dist'), 'Runtime dependencies are not allowed')


def wheel_target(filename, version):
    prefix = f'cjson5-{version}-'
    require(filename.startswith(prefix) and filename.endswith('.whl'),
            f'Unexpected wheel name/version: {filename}')
    tags = filename[len(prefix):-4].split('-')
    require(len(tags) == 3, f'Unexpected wheel tags: {filename}')
    python, abi, platforms = tags
    require(python in PYTHONS and abi == python, f'Unsupported Python/ABI: {filename}')
    targets = set()
    platform_tags = platforms.split('.')
    for platform in platform_tags:
        linux = re.fullmatch(r'manylinux_2_([0-9]+)_(x86_64|aarch64)', platform)
        legacy = re.fullmatch(r'manylinux(1|2010|2014)_(x86_64|aarch64)', platform)
        if linux and 5 <= int(linux[1]) <= 28:
            targets.add('manylinux_' + linux[2])
        elif legacy and (legacy[1] == '2014' or legacy[2] == 'x86_64'):
            targets.add('manylinux_' + legacy[2])
        elif platform in ('macosx_11_0_x86_64', 'macosx_11_0_arm64'):
            targets.add(platform.replace('macosx_11_0_', 'macosx_'))
        elif platform == 'win_amd64':
            targets.add(platform)
        else:
            raise ValueError(f'Unsupported platform tag: {filename}')
    require(len(targets) == 1, f'A wheel must cover one release platform: {filename}')
    target = targets.pop()
    if target.startswith('manylinux_'):
        # auditwheel can add older compatible tags alongside the requested
        # baseline. Require that baseline without mixing architectures or
        # admitting a tag requiring a newer glibc than the release policy.
        baseline = target.replace('manylinux_', 'manylinux_2_28_', 1)
        require(baseline in platform_tags, f'Missing manylinux_2_28 baseline: {filename}')
    return python, target


def check_member(name, roots, seen):
    # Require one unambiguous relative path on all release platforms.
    parts = name.removesuffix('/').split('/')
    require(parts[0] in roots and all(part and not part.endswith((' ', '.'))
            and '\\' not in part and ':' not in part and '\0' not in part for part in parts),
            f'Unexpected archive path: {name!r}')
    key = '/'.join(parts).casefold()
    require(key not in seen, f'Duplicate archive path: {name!r}')
    seen.add(key)


def validate_artifacts(directory, version):
    directory = Path(directory)
    require(directory.is_dir() and not directory.is_symlink(), 'Expected a distribution directory')
    files = sorted(directory.iterdir())
    require(all(not path.is_symlink() and path.is_file() for path in files),
            'Distributions must be regular files')
    sources = [path for path in files if path.name.endswith('.tar.gz')]
    wheels = [path for path in files if path.suffix == '.whl']
    require(len(sources) == 1 and len(files) == len(wheels) + 1,
            'Expected exactly one sdist and only wheel files alongside it')
    require(sources[0].name == f'cjson5-{version}.tar.gz', 'Sdist version mismatch')
    with tarfile.open(sources[0]) as archive:
        paths = set()
        for entry in archive:
            require(entry.isfile() or entry.isdir(), 'Unexpected sdist member type')
            check_member(entry.name, {f'cjson5-{version}'}, paths)
        member = archive.extractfile(f'cjson5-{version}/PKG-INFO')
        require(member is not None, 'Missing sdist metadata')
        check_metadata(member.read(), version)
    seen = set()
    for wheel in wheels:
        target = wheel_target(wheel.name, version)
        require(target not in seen, f'Duplicate wheel target: {target}')
        seen.add(target)
        with zipfile.ZipFile(wheel) as archive:
            paths = set()
            roots = {'cjson5', f'cjson5-{version}.dist-info', 'cjson5.libs'}
            for entry in archive.infolist():
                require(stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG, stat.S_IFDIR),
                        'Unexpected wheel member type')
                check_member(entry.orig_filename, roots, paths)
            metadata_path = f'cjson5-{version}.dist-info/METADATA'
            check_metadata(archive.read(metadata_path), version)
            info = BytesParser().parsebytes(archive.read(f'cjson5-{version}.dist-info/WHEEL'))
            require(info['Root-Is-Purelib'] == 'false', f'Expected a native wheel: {wheel.name}')
            names = archive.namelist()
            for name in ('cjson5/__init__.py', 'cjson5/_async.py', 'cjson5/_encoder.py',
                         'cjson5/__init__.pyi', 'cjson5/py.typed'):
                require(name in names, f'Missing {name} in {wheel.name}')
            require(any(name.startswith('cjson5/_core.') and name.endswith(('.so', '.pyd'))
                        for name in names), f'Missing native extension: {wheel.name}')
            for license in ('LICENSE', 'UNICODE-LICENSE.txt'):
                require(any(name.endswith('/' + license) for name in names),
                        f'Missing license notice: {wheel.name}')
    expected = {(python, platform) for python in PYTHONS for platform in PLATFORMS}
    require(seen == expected, f'Incomplete wheel matrix; missing {sorted(expected - seen)}')
    hashes = {}
    for path in files:
        with path.open('rb') as stream:
            hashes[path.name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    return hashes


def check_build_run(run, commit, repository):
    require(run['conclusion'] == 'success', 'Build workflow did not succeed')
    require(run['path'] == '.github/workflows/wheels.yml', 'Unexpected build workflow')
    require(run['event'] in ('push', 'workflow_dispatch'), 'PR artifacts cannot be published')
    require(run['head_sha'] == commit, 'Build commit does not match the release tag')
    require(run['repository']['full_name'] == repository, 'Build repository mismatch')


def release_artifact_id(listing, run):
    require(listing['total_count'] == len(listing['artifacts']) == 1,
            'Expected one release artifact')
    artifact = listing['artifacts'][0]
    require(artifact['name'] == 'release-distributions' and artifact['expired'] is False,
            'Expected an available release bundle')
    require(artifact['workflow_run']['id'] == run['id'], 'Artifact build run mismatch')
    identifier = artifact['id']
    require(type(identifier) is int and identifier > 0, 'Invalid release artifact ID')
    return identifier


def check_testpypi(manifest):
    url = f"https://test.pypi.org/pypi/cjson5/{manifest['version']}/json"
    with urlopen(url, timeout=30) as response:
        published = json.load(response)
    hashes = {entry['filename']: entry['digests']['sha256'] for entry in published['urls']}
    require(hashes == manifest['sha256'], 'TestPyPI files differ from the reviewed build')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', nargs='?', type=Path)
    parser.add_argument('--print-version', action='store_true')
    parser.add_argument('--tag')
    parser.add_argument('--commit')
    parser.add_argument('--write-manifest', type=Path)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--build-run', type=Path)
    parser.add_argument('--print-artifact-id', type=Path, metavar='LISTING')
    parser.add_argument('--repository')
    parser.add_argument('--testpypi', action='store_true')
    args = parser.parse_args()
    version = project_version()
    if args.print_version:
        print(version)
        return
    if args.tag is not None:
        require(args.tag == f'v{version}', 'Release tag must match project.version')
    require(args.commit is not None and re.fullmatch('[0-9a-f]{40}', args.commit),
            'A full Git commit is required')
    if args.build_run:
        run = json.loads(args.build_run.read_text(encoding='utf-8'))
        check_build_run(run, args.commit, args.repository)
    if args.print_artifact_id:
        require(args.tag and args.build_run and args.repository and args.directory is None,
                'Artifact selection requires a release tag, build run and repository')
        listing = json.loads(args.print_artifact_id.read_text(encoding='utf-8'))
        print(release_artifact_id(listing, run))
        return
    require(args.directory is not None, 'An artifact directory is required')
    manifest = {'version': version, 'commit': args.commit,
                'sha256': validate_artifacts(args.directory, version)}
    if args.manifest:
        require(json.loads(args.manifest.read_text(encoding='utf-8')) == manifest,
                'Artifact hashes, version or commit differ from the build manifest')
    if args.testpypi:
        check_testpypi(manifest)
    if args.write_manifest:
        args.write_manifest.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'Validated cjson5 {version}: sdist and {len(manifest["sha256"]) - 1} wheels')


if __name__ == '__main__':
    main()
