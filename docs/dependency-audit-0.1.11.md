# Dependency audit for 0.1.11

Checked 2026-12-29T00:31:30.952950+00:00 against live PyPI release metadata and GitHub release/tag APIs, before the release branch was pushed. This reviews version freshness and declared Python compatibility. cjson5 still has **no runtime dependencies**.

## Updates selected

| Component | Before | Release pin | Scope |
| --- | --- | --- | --- |
| [docutils](https://pypi.org/pypi/docutils/json) | 0.23.1 | 0.23.2 | Hashed development-tool dependency |
| [markdown-it-py](https://pypi.org/pypi/markdown-it-py/json) | 4.3.0 | 4.4.0 | Hashed development-tool dependency |
| [pygments](https://pypi.org/pypi/pygments/json) | 2.21.0 | 2.21.1 | Hashed development-tool dependency |
| [pyjson5](https://pypi.org/pypi/pyjson5/json) | 2.0.1 | 2.1.0 | Optional benchmark reference |
| [Lychee](https://github.com/lycheeverse/lychee/releases/tag/lychee-v0.25.0) | 0.24.2 | 0.25.0 | Markdown-link maintenance tool |

The development lock was regenerated with uv 0.9.29 using the documented universal Python 3.11 command and targeted upgrades for docutils, markdown-it-py and pygments. Its reviewed diff changes only those three versions and their hashes. Build backend pins remain unchanged. The updated package metadata permits Python 3.11–3.15; metadata alone does not establish wheel availability or successful installation on every platform. Release CI supplies cjson5 runtime/platform evidence.

Lychee 0.25.0 changes GitHub-style fragment generation and fixes link handling; the existing command is checked locally and in maintenance CI. The official local archive digest was verified before executing it. Actionlint remains at 1.7.12. No workflow permissions, trust settings, matrix sizes or publishing path changed.

## Dependency PR disposition

Both PRs had the same sole change, `pyjson5==2.0.1` → `pyjson5==2.1.0` in `requirements/benchmarks.txt`:

| PR | Reviewed head | Disposition |
| --- | --- | --- |
| [#59](https://github.com/thomaspsk/cjson5/pull/59) | `a5a9f5d1be45886d31936ff578d01d88b413c6b1` | Closed after [PR #67](https://github.com/thomaspsk/cjson5/pull/67) merged the same update with all 32 CI checks passing. |
| [#58](https://github.com/thomaspsk/cjson5/pull/58) | `275d4d41c3ac349d0c1c92e3ad8b78f426543871` | Closed after [PR #67](https://github.com/thomaspsk/cjson5/pull/67) merged the same update with all 32 CI checks passing. |

Their current heads and single-file diffs were rechecked before closing; no additional changes were discarded.

The benchmark-version guard now checks the README-selected current report against the optional pins, while the original historical corpus/report/harness checks stay frozen. Changing the reference pin requires a new full eight-library report and regenerated README; the earlier 0.1.11 report retains its measured pyjson5 2.0.1 identity.

## All audited Python pins

After the dependency audit, source-install CI was routed from the unassigned
macOS arm64 pool to the existing standard Intel label. The initial source PR
run's runner metadata and annotations identify three jobs cancelled with no
runner or executed steps, and a selective retry remained queued. This keeps all
20 source-install combinations and all test commands; Apple-silicon stays in
the full 25-wheel matrix and both five-architecture index suites. Action pins,
permissions, resource limits and required release gates are preserved. See
[verification routing](verification.md#local-and-ci-verification).

All 44 distinct declared pins were checked, including development transitives, build tools, optional references and cibuildwheel. The release pin matches the latest non-prerelease, non-yanked version available at the checked time.

| Package | Before audit | Release / latest | Source |
| --- | --- | --- | --- |
| backports-tarfile | 1.2.0 | 1.2.0 | [PyPI metadata](https://pypi.org/pypi/backports-tarfile/json) |
| build | 1.6.1 | 1.6.1 | [PyPI metadata](https://pypi.org/pypi/build/json) |
| certifi | 2026.11.20 | 2026.11.20 | [PyPI metadata](https://pypi.org/pypi/certifi/json) |
| cffi | 2.1.1 | 2.1.1 | [PyPI metadata](https://pypi.org/pypi/cffi/json) |
| charset-normalizer | 3.5.3 | 3.5.3 | [PyPI metadata](https://pypi.org/pypi/charset-normalizer/json) |
| cibuildwheel | 4.4.0 | 4.4.0 | [PyPI metadata](https://pypi.org/pypi/cibuildwheel/json) |
| colorama | 0.4.6 | 0.4.6 | [PyPI metadata](https://pypi.org/pypi/colorama/json) |
| cryptography | 51.0.1 | 51.0.1 | [PyPI metadata](https://pypi.org/pypi/cryptography/json) |
| docutils | 0.23.1 | 0.23.2 | [PyPI metadata](https://pypi.org/pypi/docutils/json) |
| id | 1.6.1 | 1.6.1 | [PyPI metadata](https://pypi.org/pypi/id/json) |
| idna | 3.22 | 3.22 | [PyPI metadata](https://pypi.org/pypi/idna/json) |
| importlib-metadata | 10.2.0 | 10.2.0 | [PyPI metadata](https://pypi.org/pypi/importlib-metadata/json) |
| jaraco-classes | 3.4.0 | 3.4.0 | [PyPI metadata](https://pypi.org/pypi/jaraco-classes/json) |
| jaraco-context | 6.1.2 | 6.1.2 | [PyPI metadata](https://pypi.org/pypi/jaraco-context/json) |
| jaraco-functools | 4.6.0 | 4.6.0 | [PyPI metadata](https://pypi.org/pypi/jaraco-functools/json) |
| jeepney | 0.9.0 | 0.9.0 | [PyPI metadata](https://pypi.org/pypi/jeepney/json) |
| keyring | 25.7.0 | 25.7.0 | [PyPI metadata](https://pypi.org/pypi/keyring/json) |
| lazy-importer | 0.1.0 | 0.1.0 | [PyPI metadata](https://pypi.org/pypi/lazy-importer/json) |
| markdown-it-py | 4.3.0 | 4.4.0 | [PyPI metadata](https://pypi.org/pypi/markdown-it-py/json) |
| mdurl | 0.1.2 | 0.1.2 | [PyPI metadata](https://pypi.org/pypi/mdurl/json) |
| meteorjson | 3.13.0 | 3.13.0 | [PyPI metadata](https://pypi.org/pypi/meteorjson/json) |
| more-itertools | 11.2.1 | 11.2.1 | [PyPI metadata](https://pypi.org/pypi/more-itertools/json) |
| msgspec | 0.23.0 | 0.23.0 | [PyPI metadata](https://pypi.org/pypi/msgspec/json) |
| nh3 | 0.3.8 | 0.3.8 | [PyPI metadata](https://pypi.org/pypi/nh3/json) |
| orjson | 3.13.0 | 3.13.0 | [PyPI metadata](https://pypi.org/pypi/orjson/json) |
| packaging | 26.4 | 26.4 | [PyPI metadata](https://pypi.org/pypi/packaging/json) |
| pycparser | 3.12 | 3.12 | [PyPI metadata](https://pypi.org/pypi/pycparser/json) |
| pygments | 2.21.0 | 2.21.1 | [PyPI metadata](https://pypi.org/pypi/pygments/json) |
| pyjson5 | 2.0.1 | 2.1.0 | [PyPI metadata](https://pypi.org/pypi/pyjson5/json) |
| pyproject-hooks | 1.3.3 | 1.3.3 | [PyPI metadata](https://pypi.org/pypi/pyproject-hooks/json) |
| python-rapidjson | 1.26 | 1.26 | [PyPI metadata](https://pypi.org/pypi/python-rapidjson/json) |
| pywin32-ctypes | 0.2.3 | 0.2.3 | [PyPI metadata](https://pypi.org/pypi/pywin32-ctypes/json) |
| readme-renderer | 46.0 | 46.0 | [PyPI metadata](https://pypi.org/pypi/readme-renderer/json) |
| requests | 2.34.2 | 2.34.2 | [PyPI metadata](https://pypi.org/pypi/requests/json) |
| requests-toolbelt | 1.0.0 | 1.0.0 | [PyPI metadata](https://pypi.org/pypi/requests-toolbelt/json) |
| rfc3986 | 2.0.0 | 2.0.0 | [PyPI metadata](https://pypi.org/pypi/rfc3986/json) |
| rich | 15.0.0 | 15.0.0 | [PyPI metadata](https://pypi.org/pypi/rich/json) |
| secretstorage | 3.5.0 | 3.5.0 | [PyPI metadata](https://pypi.org/pypi/secretstorage/json) |
| setuptools | 84.2.1 | 84.2.1 | [PyPI metadata](https://pypi.org/pypi/setuptools/json) |
| twine | 7.0.0 | 7.0.0 | [PyPI metadata](https://pypi.org/pypi/twine/json) |
| ujson | 6.1.0 | 6.1.0 | [PyPI metadata](https://pypi.org/pypi/ujson/json) |
| urllib3 | 2.8.1 | 2.8.1 | [PyPI metadata](https://pypi.org/pypi/urllib3/json) |
| wheel | 0.48.0 | 0.48.0 | [PyPI metadata](https://pypi.org/pypi/wheel/json) |
| zipp | 4.1.2 | 4.1.2 | [PyPI metadata](https://pypi.org/pypi/zipp/json) |

## Pinned CI actions

All seven existing full-commit action pins match their latest stable release tags, including resolution of annotated tags. No action SHA update is needed.

| Action | Latest stable tag | Verified commit |
| --- | --- | --- |
| [actions/checkout](https://github.com/actions/checkout/releases/tag/v7.0.1) | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| [actions/setup-python](https://github.com/actions/setup-python/releases/tag/v7.1.0) | v7.1.0 | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |
| [actions/upload-artifact](https://github.com/actions/upload-artifact/releases/tag/v7.0.2) | v7.0.2 | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |
| [actions/download-artifact](https://github.com/actions/download-artifact/releases/tag/v8.0.2) | v8.0.2 | `9000827ccba6bdab643e8b6fd33ac0654aef8333` |
| [pypa/cibuildwheel](https://github.com/pypa/cibuildwheel/releases/tag/v4.4.0) | v4.4.0 | `c00fd09edf27d24e38c7ca523f71e198115bee93` |
| [pypa/gh-action-pypi-publish](https://github.com/pypa/gh-action-pypi-publish/releases/tag/v1.14.3) | v1.14.3 | `7245906fb61fa33a13554f9d5fb856fe61758086` |
| [lycheeverse/lychee-action](https://github.com/lycheeverse/lychee-action/releases/tag/v2.9.0) | v2.9.0 | `e7477775783ea5526144ba13e8db5eec57747ce8` |
