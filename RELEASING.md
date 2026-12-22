# Releasing ErrorBuddy to PyPI

The distribution name is `errorbuddy-offline`. Its import name and module
runner remain `errorbuddy`. The unrelated PyPI project named `errorbuddy`
uses the same import path. Keep them in separate environments.

## One-time publisher setup

Sign in as the intended PyPI owner. For the first publication, use
[PyPI's pending publisher form](https://pypi.org/manage/account/publishing/)
and select GitHub. For later changes, edit the publisher in the existing
project's settings. Match the workflow configuration exactly.

| PyPI field | Value |
| --- | --- |
| PyPI project | `errorbuddy-offline` |
| Owner | `BilalSajid202` |
| Repository | `ErrorBuddy` |
| Workflow filename | `acceptance.yml` |
| Environment | `pypi` |

Restrict the GitHub `pypi` environment to `main` and consider a required reviewer.
Only the publish job requests an identity token. No PyPI API token is needed.
A [pending publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)
does not reserve the name. Verify ownership before the first upload.

## Check a candidate

Use a clean checkout of the target commit and a fresh virtual environment.
Run the following at the repository root with Python 3.12 and a recent pip
that provides the `--python` option. The default build
creates the source archive first, then builds the wheel from that archive.

```sh
python -m pip install build twine
python -m tools.catalog
git diff --exit-code -- CATALOG.md
python -m unittest discover -v
python -m build
python -m twine check --strict "dist/*"
python -m tools.offline
```

Check the version in `errorbuddy/__init__.py`, installation examples, release
notes and [test evidence](EVIDENCE.md). Run `python -m tools.benchmark` on the
reference machine when updating timing evidence. Review its changes before
committing. Use a new version for each release.

## Publish the verified artifacts

1. Open [Acceptance and PyPI release](https://github.com/BilalSajid202/ErrorBuddy/actions/workflows/acceptance.yml).
   Pushes and pull requests build and check distributions without publishing.
2. Select **Run workflow** on `main`. An empty version runs checks only.
   Entering the exact package version requests a **public upload** after the
   build and all nine test combinations pass.
3. Review the run and approve the environment if configured. The publish job
   downloads the same `distributions` artifact used by the matrix. It uses
   [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/using-a-publisher/).
4. Verify the owner, version, source link, wheel and source archive on the
   [project page](https://pypi.org/project/errorbuddy-offline/). In a fresh
   environment outside the checkout, smoke-test the released version.

```sh
python -m pip install --only-binary=:all: --no-deps errorbuddy-offline==1.0.0
python -m errorbuddy --version
python -c "import errorbuddy as eb; assert eb.diagnose(TimeoutError())['rule_id'] == 'RT-01'"
```

If a publish job fails, inspect the PyPI project and job logs before retrying.
For an identity mismatch, compare the owner, repository, workflow filename and
environment against the publisher entry. For a partial upload, inspect which
files reached PyPI before deciding how to recover. Never paste credentials into
workflow inputs or issues.
