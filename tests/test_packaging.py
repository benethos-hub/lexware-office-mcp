"""What the package ships, and what the documentation says it is.

Two kinds of thing that break without breaking anything: a file that quietly
stops being packed, and a version quoted as an example that nobody thought to
move at release time.
"""

from __future__ import annotations

import json
import re
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

import pytest

from benethos_lexware_office_mcp import __version__, cli

PACKAGE_DIR = Path(cli.__file__).resolve().parent
REPO = PACKAGE_DIR.parents[1]
MARKER = PACKAGE_DIR / "py.typed"
DOCKERFILE = REPO / "containers" / "images" / "lexware-office-mcp" / "Dockerfile"


def test_the_typing_marker_sits_beside_the_code() -> None:
    """Without it a type checker skips this package, annotations and all.

    Deleting the file breaks type checking for everyone who imports this
    package, and breaks no test, no import and no build - the loss would be
    silent. Whether it survives into the wheel is a separate question, asked
    in the release workflow, because a file that exists is not a file that
    ships.
    """
    assert MARKER.is_file(), f"{MARKER.name} is what makes the annotations visible"
    assert MARKER.read_bytes() == b"", "PEP 561 wants the marker empty"


# The documentation quotes the current version in several places, most of them
# an example somebody is meant to copy. The failure mode is forgetting at
# release time, not difficulty, so this asserts rather than rewrites: the
# suite goes red until the examples agree with the package. The lockfile
# carries the version too, and `uv lock --check` in CI watches that one.
VERSION_EXAMPLES = (
    # The exact pin the client configuration shows.
    ("README.md", r"benethos-lexware-office-mcp==(\d+\.\d+\.\d+)"),
    # An exact image tag in backticks. The minor line beside it has only two
    # components, so it is not matched here - it is checked below instead.
    ("README.md", r"`:(\d+\.\d+\.\d+)`"),
    # The version the production folder runs.
    ("containers/production/.env.example", r"(?m)^LXO_VERSION=(\d+\.\d+\.\d+)$"),
    # The status line each document opens with.
    ("README.md", r"\*\*Status: (\d+\.\d+\.\d+)"),
    ("docs/CONCEPT.md", r"\*\*Status: (\d+\.\d+\.\d+)"),
    # The start line the log catalogue shows as an example.
    ("docs/LOGGING.md", r"`(\d+\.\d+\.\d+) started over stdio`"),
    # The answer of server_status that docs/concept/tools.md section 8 shows.
    ("docs/concept/tools.md", r"(?m)^version: (\d+\.\d+\.\d+)$"),
    # The MCP Registry entry: its own version and the PyPI package's, then
    # the image tag, which carries the version in place of a field of its own.
    (".github/publish/mcp-registry/server.json", r'"version": "(\d+\.\d+\.\d+)"'),
    (".github/publish/mcp-registry/server.json", r'-mcp:(\d+\.\d+\.\d+)"'),
    # The bundle the entry offers, as a release asset: its tag and file name.
    (".github/publish/mcp-registry/server.json", r"/download/v(\d+\.\d+\.\d+)/"),
    (".github/publish/mcp-registry/server.json", r"-mcp-(\d+\.\d+\.\d+)\.mcpb"),
    # The Claude Desktop bundle's manifest, committed as it ships.
    (".github/publish/mcpb/manifest.json", r'"version": "(\d+\.\d+\.\d+)"'),
)

# The minor-line tag, which follows patch releases rather than naming one. It
# is right for it to stay put across a patch bump and wrong for it to stay put
# across a minor one, so it is compared against the first two components rather
# than against the whole version. Nothing else here would notice: the tag keeps
# resolving, it simply stops at the previous line and never sees this release.
MINOR_LINE_EXAMPLES = (
    ("README.md", r"`:(\d+\.\d+)`"),
    ("containers/production/.env.example", r"`(\d+\.\d+)`"),
    # The release list names it as the one to move with a minor release.
    ("docs/RELEASING.md", r"`:(\d+\.\d+)`"),
)


@pytest.mark.parametrize(("relative_path", "pattern"), VERSION_EXAMPLES)
def test_the_documented_version_examples_are_current(
    relative_path: str, pattern: str
) -> None:
    text = (REPO / relative_path).read_text(encoding="utf-8")
    found = re.findall(pattern, text)

    # A pattern that has stopped matching would pass while checking nothing.
    assert found, f"{relative_path} no longer contains {pattern!r}"

    stale = sorted({v for v in found if v != __version__})
    assert not stale, (
        f"{relative_path} still shows {stale}, the package is at "
        f"{__version__}. Anyone copying that "
        "example uses an older release than the one they are reading about."
    )


@pytest.mark.parametrize(("relative_path", "pattern"), MINOR_LINE_EXAMPLES)
def test_the_documented_minor_line_examples_are_current(
    relative_path: str, pattern: str
) -> None:
    text = (REPO / relative_path).read_text(encoding="utf-8")
    found = re.findall(pattern, text)

    assert found, f"{relative_path} no longer contains {pattern!r}"

    major, minor, *_ = __version__.split(".")
    current = f"{major}.{minor}"
    stale = sorted({v for v in found if v != current})
    assert not stale, (
        f"{relative_path} still offers {stale} as the minor line to follow, but "
        f"the package is on {current}. That tag stops at the previous minor and "
        "never sees this release."
    )


def test_the_changelog_has_a_section_for_this_version() -> None:
    """Its heading, its link, and the unreleased link starting after it."""
    version = re.escape(__version__)
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    compare = re.escape("https://github.com/benethos-hub/lexware-office-mcp/compare/")

    assert re.search(rf"^## \[{version}\] - \d{{4}}-\d{{2}}-\d{{2}}$", text, re.M)
    assert re.search(rf"^\[{version}\]: {compare}v[\d.]+\.\.\.v{version}$", text, re.M)
    assert re.search(rf"^\[Unreleased\]: {compare}v{version}\.\.\.HEAD$", text, re.M)


def test_the_roadmap_has_a_row_for_this_version() -> None:
    text = (REPO / "docs" / "ROADMAP.md").read_text(encoding="utf-8")

    assert f"\n| {__version__} | " in text


def test_the_version_check_would_notice_a_stale_example() -> None:
    """The guard is worth having only if it fires."""
    pattern = r"benethos-lexware-office-mcp==(\d+\.\d+\.\d+)"
    sample = 'uvx "benethos-lexware-office-mcp==0.0.1"'

    found = re.findall(pattern, sample)

    assert found == ["0.0.1"]
    assert found != [__version__]


# -- which Python versions this project claims ------------------------------

# A new Python is named in several places, and each of them is one line, so
# adding it to some and forgetting the rest is easy and fails nothing: the
# classifiers say what PyPI shows, the matrix what is tested, the coverage
# version where the floor is held, the lowest-versions job and requires-python
# where support begins, and CLAUDE.md what a developer sets up. The test and
# lowest-versions jobs call the organisation's reusable workflows, whose
# defaults could move on their own, so ci.yml passes the versions explicitly
# and these checks read them there.


def _versions(text: str) -> list[str]:
    return sorted(set(re.findall(r"3\.\d+", text)), key=lambda v: int(v[2:]))


def _job_input(ci: str, workflow: str, name: str) -> str | None:
    """The value ci.yml passes as ``name`` to the job that calls ``workflow``."""
    block = re.search(
        rf"uses: benethos-hub/\.github/\.github/workflows/{re.escape(workflow)}"
        r"@\S+\n {4}with:\n((?: {6}.*\n)+)",
        ci,
    )
    if block is None:
        return None
    value = re.search(rf"^ {{6}}{re.escape(name)}: (.+)$", block.group(1), re.M)
    return value.group(1).strip().strip("'\"") if value else None


def _python_claims(pyproject: str, ci: str, claude: str) -> list[str]:
    """Every place that names a Python version, held against the CI matrix.

    Returns what disagrees, so that an empty list is the pass and the test
    that feeds it a matrix with one more version can see the guard fire.
    """
    import tomllib

    project = tomllib.loads(pyproject)["project"]
    matrix = _job_input(ci, "python-tests.yml", "python-versions")
    if matrix is None:
        return ["ci.yml no longer passes python-versions to the test job"]
    tested = _versions(matrix)
    oldest, newest = tested[0], tested[-1]

    problems = []
    classified = _versions(
        " ".join(
            c
            for c in project["classifiers"]
            if re.fullmatch(r"Programming Language :: Python :: 3\.\d+", c)
        )
    )
    if classified != tested:
        problems.append(f"classifiers name {classified}, the matrix tests {tested}")
    if project["requires-python"] != f">={oldest}":
        problems.append(
            f"requires-python is {project['requires-python']!r}, "
            f"the oldest tested is {oldest}"
        )
    measured = _job_input(ci, "python-tests.yml", "coverage-python")
    if measured != newest:
        problems.append(
            f"coverage is measured on {measured}, the newest tested is {newest}"
        )
    lowest = _job_input(ci, "python-lowest-versions.yml", "python-version")
    if lowest != oldest:
        problems.append(
            f"lowest-versions runs on {lowest}, the oldest tested is {oldest}"
        )
    environment = re.findall(r"Python (3\.\d+)-(3\.\d+)\.", claude)
    if environment != [(oldest, newest)]:
        problems.append(f"CLAUDE.md names {environment}, the matrix {oldest}-{newest}")
    return problems


def test_coverage_measures_this_package_against_its_floor() -> None:
    """What CLAUDE.md promises for the coverage run, passed to the workflow.

    Left empty, the workflow would measure whatever the coverage
    configuration says, and its default floor could move in another
    repository.
    """
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    assert _job_input(ci, "python-tests.yml", "cov") == "benethos_lexware_office_mcp"
    assert _job_input(ci, "python-tests.yml", "cov-fail-under") == "80"
    assert _job_input(ci, "python-tests.yml", "badge") == "true"


def test_the_coverage_badge_is_published_from_main_alone() -> None:
    """The README's badge reads the badges branch, which a push to main fills.

    A pull request never runs the job, so it can be no required check, and
    without contents: write it cannot push the badge.
    """
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    job = ci.split("\n  coverage-badge:\n", 1)[1].split("\n\n", 1)[0]
    readme = (REPO / "README.md").read_text(encoding="utf-8")

    assert "if: github.event_name == 'push'" in job
    assert "needs: test" in job
    assert "contents: write" in job
    assert (
        "raw.githubusercontent.com/benethos-hub/lexware-office-mcp/badges/coverage.json"
        in readme
    )


def _python_files() -> tuple[str, str, str]:
    return (
        (REPO / "pyproject.toml").read_text(encoding="utf-8"),
        (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"),
        (REPO / "CLAUDE.md").read_text(encoding="utf-8"),
    )


def test_every_place_names_the_python_versions_the_matrix_tests() -> None:
    assert _python_claims(*_python_files()) == []


def test_the_python_check_would_notice_a_version_added_halfway() -> None:
    """A new Python in the matrix alone trips every other place."""
    pyproject, ci, claude = _python_files()
    newest = _versions(_job_input(ci, "python-tests.yml", "python-versions") or "")[-1]
    following = f"3.{int(newest[2:]) + 1}"
    halfway = ci.replace(f'"{newest}"]\'', f'"{newest}", "{following}"]\'', 1)

    assert halfway != ci
    problems = _python_claims(pyproject, halfway, claude)

    assert [p.split(" ", 1)[0] for p in problems] == [
        "classifiers",
        "coverage",
        "CLAUDE.md",
    ]


# -- what Docker keeps of the output ----------------------------------------

CONTAINERS = REPO / "containers"
# Development first, production second, in every test that tells them apart.
COMPOSE_FILES = (
    CONTAINERS / "development" / "compose.yaml",
    CONTAINERS / "production" / "compose.yaml",
)


def test_the_publishing_environment_is_named_for_the_package() -> None:
    """pypi- and the package's name, the one PyPI's publisher is bound to.

    A renamed environment is refused by PyPI at the next release, not before.
    """
    import tomllib

    project = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    environment = f"pypi-{project['project']['name']}"

    assert f"\n      name: {environment}\n" in _publish_job("pypi-publish")
    assert environment in _publish_header()


def test_the_image_is_pushed_under_the_package_name_alone() -> None:
    """The repository's name got the 0.4 patch releases and none after.

    The tag is read as PEP 440 and checked against pyproject.toml, which is
    what the organisation's action does unless told otherwise, so neither
    input is set here.
    """
    steps = _publish_steps("ghcr-publish")

    assert "uses: benethos-hub/.github/actions/publish/ghcr@main" in steps
    assert "\n          image: benethos-lexware-office-mcp\n" in steps
    assert "version-scheme:" not in steps
    assert "version-file:" not in steps


def test_the_release_reuses_the_arm64_layers_ci_builds() -> None:
    """ci.yml's arm64 build caches without a scope, which buildx calls buildkit."""
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    assert "cache-to: type=gha,mode=max\n" in ci
    assert "\n          cache-scope: buildkit\n" in _publish_steps("ghcr-publish")


def test_a_manual_run_pushes_the_image_from_main_only() -> None:
    """`edge` is public, and a manual run can be started on any branch."""
    assert (
        "if: github.event_name == 'release' || github.ref == 'refs/heads/main'"
        in _publish_job("ghcr-publish")
    )


def test_the_upload_and_the_trial_check_the_same_wheel() -> None:
    """The trial runs on a manual run, without the environment and OIDC."""
    upload, trial = _publish_job("pypi-publish"), _publish_job("pypi-trial")

    assert "if: github.event_name == 'release'" in upload
    assert "id-token: write" in upload
    assert "if: github.event_name == 'workflow_dispatch'" in trial
    assert "environment:" not in trial
    assert "id-token" not in trial
    contents = [
        steps.split("wheel-contains: |\n", 1)[1].rstrip()
        for steps in (_publish_steps("pypi-publish"), _publish_steps("pypi-trial"))
    ]
    assert contents[0] == contents[1]
    assert "benethos_lexware_office_mcp/env.sample" in contents[0]
    assert "\n          dry-run: true\n" in _publish_steps("pypi-trial")


@pytest.mark.parametrize(
    ("job", "action"),
    [
        ("pypi-publish", "pypi"),
        ("pypi-trial", "pypi"),
        ("ghcr-publish", "ghcr"),
        ("mcpb-bundle", "mcpb"),
        ("mcp-registry", "mcp-registry"),
    ],
)
def test_every_upload_is_the_organisations_action(job: str, action: str) -> None:
    """Each action checks the release tag against its version file first."""
    assert f"uses: benethos-hub/.github/actions/publish/{action}@main" in (
        _publish_steps(job)
    )


def _publish_header() -> str:
    workflow = (REPO / ".github" / "workflows" / "publish.yml").read_text(
        encoding="utf-8"
    )
    return workflow.split("\non:\n", 1)[0]


def _publish_steps(name: str) -> str:
    workflow = (REPO / ".github" / "workflows" / "publish.yml").read_text(
        encoding="utf-8"
    )
    rest = workflow.split(f"\n  {name}:\n", 1)[1]
    job = re.split(r"\n  [a-z-]+:\n", rest, maxsplit=1)[0]
    # The comment above the next job is not part of this one.
    return job.split("steps:", 1)[1].split("\n\n  #", 1)[0]


def _publish_job(name: str) -> str:
    """One job of publish.yml up to its steps, or all of it for a call."""
    workflow = (REPO / ".github" / "workflows" / "publish.yml").read_text(
        encoding="utf-8"
    )
    rest = workflow.split(f"\n  {name}:\n", 1)[1]
    job = re.split(r"\n  [a-z-]+:\n", rest, maxsplit=1)[0]
    return job.split("steps:", 1)[0]


@pytest.mark.parametrize(
    "job", ["pypi-publish", "pypi-trial", "ghcr-publish", "mcpb-bundle"]
)
def test_nothing_is_built_before_the_ci_gate(job: str) -> None:
    """A version on PyPI cannot be replaced, so every upload waits for it.

    The registry entry needs these three, so it waits as well.
    """
    assert "\n    needs: ci-passed\n" in _publish_job(job)


def test_the_ci_gate_is_the_organisations_and_may_read_the_runs() -> None:
    """A reusable workflow never gets more rights than its caller grants."""
    gate = _publish_job("ci-passed")

    assert (
        "uses: benethos-hub/.github/.github/workflows/python-release-ci-passed.yml@main"
        in gate
    )
    assert "      actions: read" in gate
    assert "      contents: read" in gate
    assert "\n      audit: true" in gate
    # The same condition as the image job, so a manual run on main is gated
    # and one on any other branch, which builds nothing, does not wait.
    assert (
        "if: github.event_name == 'release' || github.ref == 'refs/heads/main'" in gate
    )


def test_every_action_is_pinned_to_a_commit_with_its_version() -> None:
    """A tag is a pointer its publisher can move, a commit is not.

    The version comment is what Dependabot reads to raise the pin. The
    exceptions are the organisation's own reusable workflows and publishing
    actions, whose rules
    are meant to move with the organisation, see ci.yml. They are named one
    by one, so a new unpinned reference still has to be added here.
    """
    pinned = re.compile(r"uses: [\w.-]+/[\w.-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")
    organisation = (
        {
            f"uses: benethos-hub/.github/.github/workflows/{name}.yml@main"
            for name in (
                "brand",
                "python-lint",
                "python-tests",
                "python-lowest-versions",
                "python-dependency-audit",
                "python-release-ci-passed",
                "coverage-badge",
                "freshness",
                "codeql",
                "dockerfile-lint",
            )
        }
        | {
            f"- uses: benethos-hub/.github/actions/publish/{name}@main"
            for name in ("pypi", "ghcr", "mcpb", "mcp-registry")
        }
        | {"uses: benethos-hub/.github/actions/python/freshness-newest@main"}
    )
    loose = [
        f"{workflow.name}: {line.strip()}"
        for workflow in (REPO / ".github" / "workflows").glob("*.yml")
        for line in workflow.read_text(encoding="utf-8").splitlines()
        if "uses:" in line
        and not pinned.search(line)
        and line.strip() not in organisation
    ]

    assert loose == []


FRESHNESS = (REPO / ".github" / "workflows" / "freshness.yml").read_text(
    encoding="utf-8"
)


def _job(workflow: str, name: str) -> str:
    """One job of a workflow, up to the next key at a job's indentation."""
    rest = workflow.split(f"\n  {name}:\n", 1)[1]
    return re.split(r"\n\n  (?=\S)", rest, maxsplit=1)[0].rstrip()


def _freshness_job(name: str) -> str:
    """One job of freshness.yml."""
    return _job(FRESHNESS, name)


def test_the_freshness_report_runs_on_a_schedule_and_writes_issues_only() -> None:
    """The daily report is the organisation's, see docs/freshness.md there.

    What can go wrong here is the call: a trigger other than the schedule,
    the hand and the run after Publish, a permission beyond issues, two
    issues under one title, or a run without the concurrency group, which
    would let two runs edit the one issue at once. The run after Publish
    names that workflow as its ``name:`` reads, and GitHub says nothing when
    the name it was given matches none.
    """
    on = FRESHNESS.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
    assert "schedule:" in on
    assert "workflow_dispatch:" in on
    assert "workflow_run:\n    workflows: [Publish]\n    types: [completed]\n" in on
    publish = (REPO / ".github" / "workflows" / "publish.yml").read_text(
        encoding="utf-8"
    )
    assert publish.startswith("name: Publish\n")
    assert "push" not in on
    assert "pull_request" not in on
    assert "concurrency:\n  group: freshness\n" in FRESHNESS
    jobs = FRESHNESS.split("\njobs:\n", 1)[1]
    assert "uses: benethos-hub/.github/.github/workflows/freshness.yml@main" in jobs
    permissions = re.findall(r"^\s+(\w+): (read|write)$", jobs, re.MULTILINE)
    assert permissions == [("contents", "read"), ("issues", "write")]
    titles = re.findall(r"^\s+(?:issue|alarm)-title: (.+)$", jobs, re.MULTILINE)
    assert titles == [
        "Pinned versions have newer releases",
        "Newest dependency versions break the server",
    ]


def test_the_newest_job_feeds_the_report_and_runs_the_stdio_check() -> None:
    """The organisation's job of the repository, with this project's check.

    The artifact name is what the report expects for the job extra-jobs
    names, and the call waits for the job without being cancelled with it,
    so a job that died before its upload is a line in the issue. The check
    is the stdio script, which has no exit code for a rate limit, so the
    actions keep their default.
    """
    newest = _freshness_job("newest")
    assert "uses: benethos-hub/.github/actions/python/freshness-newest@main" in newest
    assert "extras: dev" in newest, "the test tools live in the dev extra"
    assert "check: uv run --frozen python tests/stdio_check.py" in newest
    assert "findings: ${{ runner.temp }}/freshness/newest" in newest
    assert "name: freshness-newest" in newest
    assert "path: ${{ runner.temp }}/freshness/newest" in newest
    call = _freshness_job("freshness")
    assert "needs: newest" in call
    assert "if: ${{ !cancelled() }}" in call
    assert "extra-jobs: newest" in call
    assert "index: true" in call
    assert "index-check: $FRESHNESS_PYTHON tests/stdio_check.py" in call
    assert "rate-limit-exit-code" not in FRESHNESS


CI = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
CODEQL = (REPO / ".github" / "workflows" / "codeql.yml").read_text(encoding="utf-8")


def test_the_codeql_job_and_the_weekly_run_make_one_call() -> None:
    """One analysis in two places, so a change to one is a change to both.

    A category of their own would file the same findings twice, and the
    upload needs one permission and the called workflow gets no more.
    """
    job = _job(CI, "codeql")
    assert job == _job(CODEQL, "codeql")
    assert "uses: benethos-hub/.github/.github/workflows/codeql.yml@main" in job
    assert "category:" not in job
    permissions = re.findall(r"^\s+([\w-]+): (read|write)$", job, re.MULTILINE)
    assert permissions == [("contents", "read"), ("security-events", "write")]


def test_codeql_reads_every_language_of_the_repository() -> None:
    """The configuration interface's script is code as well as the server."""
    assert list((REPO / "src").rglob("*.js")), "no script left, drop the language"
    assert "languages: python,javascript-typescript,actions" in _job(CI, "codeql")


def test_the_weekly_codeql_run_is_weekly_and_by_hand_only() -> None:
    """Only a run on a schedule reads code nobody changed with new queries."""
    on = CODEQL.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
    assert re.search(r'cron: "\d+ \d+ \* \* [0-6]"', on), "one weekday, once"
    assert "workflow_dispatch:" in on
    assert "push" not in on
    assert "pull_request" not in on


def _dockerfiles() -> list[Path]:
    files = list((REPO / "containers").rglob("Dockerfile*"))
    assert files, "no Dockerfile in the repository"
    return files


def test_the_dockerfile_lint_job_reads_every_dockerfile() -> None:
    """A pattern that misses a file reports nothing and looks like a clean file."""
    job = _job(CI, "dockerfile-lint")
    assert (
        "uses: benethos-hub/.github/.github/workflows/dockerfile-lint.yml@main" in job
    )
    patterns = re.findall(r"^\s+files: (.+)$", job, re.MULTILINE)[0].split()
    for path in _dockerfiles():
        relative = path.relative_to(REPO).as_posix()
        assert any(fnmatch(relative, pattern) for pattern in patterns), relative


def test_every_registry_a_from_line_pulls_from_is_trusted() -> None:
    """An image from elsewhere is a finding, so the list names what is used."""
    job = _job(CI, "dockerfile-lint")
    trusted = re.findall(r"^\s+trusted-registries: (.+)$", job, re.MULTILINE)[0].split()
    for path in _dockerfiles():
        for image in re.findall(r"^FROM (\S+)", path.read_text("utf-8"), re.MULTILINE):
            # The first path component is a registry only when it looks like
            # a host: python:3.15-slim comes from Docker Hub.
            first, slash, _ = image.partition("/")
            registry = first if slash and "." in first else "docker.io"
            assert registry in trusted, f"{image} comes from {registry}"


def test_the_dockerfile_lint_job_may_upload_and_nothing_more() -> None:
    job = _job(CI, "dockerfile-lint")
    permissions = re.findall(r"^\s+([\w-]+): (read|write)$", job, re.MULTILINE)
    assert permissions == [("contents", "read"), ("security-events", "write")]


def test_the_stdio_check_is_a_script_and_not_a_test() -> None:
    """pytest collects test_*.py, so the name keeps it out of the suite.

    It spawns a process and speaks the wire protocol, which is slow and
    brittle as a gate, see docs/concept/testing.md section 14.3. It imports nothing from
    the suite's helpers, because the published package is one of the
    environments it runs in and pytest is not installed there.
    """
    script = REPO / "tests" / "stdio_check.py"
    assert script.is_file()
    assert not script.name.startswith("test_")
    text = script.read_text(encoding="utf-8")
    assert "from helpers import" not in text
    assert "import pytest" not in text
    assert "sys.exit(anyio.run(main))" in text


def test_every_image_the_build_pulls_is_pinned_by_digest() -> None:
    """By tag for the reader and Dependabot, by digest for the content."""
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    pulled = re.findall(r"^(?:FROM|COPY --from=)\s*(\S+)", dockerfile, re.MULTILINE)
    # A stage of this file is named without a registry or a tag.
    external = [image for image in pulled if ":" in image or "/" in image]

    assert len(external) == 3
    assert all(re.search(r":[\w.-]+@sha256:[0-9a-f]{64}$", image) for image in external)


def test_the_settings_file_in_the_image_is_for_its_owner_alone() -> None:
    """It comes to hold the bearer token and the API key, and an update keeps
    the mode of the file it replaces, so the mode it starts with is the one
    it keeps."""
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    created = re.findall(r"^RUN .*touch /config/\.env.*$", dockerfile, re.MULTILINE)

    assert len(created) == 1
    assert "chmod 600 /config/.env" in created[0]


def test_every_image_is_pulled_where_dependabot_reads() -> None:
    """By a FROM line. Dependabot does not see an image in `COPY --from=`."""
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    copied = re.findall(r"^COPY --from=(\S+)", dockerfile, re.MULTILINE)

    assert copied
    assert all(":" not in source and "/" not in source for source in copied)


def test_no_frontend_is_pulled_by_a_moving_tag() -> None:
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")

    assert not re.search(r"^#\s*syntax=", dockerfile, re.MULTILINE)


def test_every_build_and_dependabot_name_the_dockerfile() -> None:
    """It is not where Docker looks by itself, so each of them has to say so.

    A build that forgets fails loudly. Dependabot pointed at a folder without
    a Dockerfile does not: it proposes nothing, and the base image ages.
    """
    relative = DOCKERFILE.relative_to(REPO).as_posix()
    folder = DOCKERFILE.parent.relative_to(REPO).as_posix()
    github = REPO / ".github"
    ci = (github / "workflows" / "ci.yml").read_text(encoding="utf-8")
    publish = (github / "workflows" / "publish.yml").read_text(encoding="utf-8")
    dependabot = (github / "dependabot.yml").read_text(encoding="utf-8")

    assert ci.count(f"-f {relative} ") == 1
    assert ci.count(f"file: {relative}\n") == 1
    assert publish.count(f"dockerfile: {relative}\n") == 1
    assert f'directory: "/{folder}"' in dependabot


def _services(compose: Path) -> dict[str, str]:
    """Each service's block of a Compose file, by name, comments dropped.

    Read as text rather than parsed: a YAML parser is not a dependency of this
    project, and these files are written by hand in one shape.
    """
    text = compose.read_text(encoding="utf-8")
    body = text.split("\nservices:\n", 1)[1].split("\nvolumes:\n", 1)[0]
    lines = [line for line in body.splitlines() if not line.strip().startswith("#")]
    blocks = re.split(r"^  ([a-z][\w-]*):$", "\n".join(lines), flags=re.MULTILINE)
    return dict(zip(blocks[1::2], blocks[2::2], strict=True))


@pytest.mark.parametrize("compose", COMPOSE_FILES, ids=lambda path: path.parent.name)
def test_compose_caps_the_log_docker_keeps(compose: Path) -> None:
    """Five files of 10 MB, the json-file driver's own rotation.

    Without it Docker keeps every access line for the life of the container,
    and a restart is the same container.
    """
    text = compose.read_text(encoding="utf-8")

    block = re.search(r"^x-logging: &logging\n((?:  .*\n)+)", text, flags=re.MULTILINE)
    assert block is not None, "the shared logging block is gone"
    assert "driver: json-file" in block.group(1)
    assert 'max-size: "10m"' in block.group(1)
    assert 'max-file: "5"' in block.group(1)


@pytest.mark.parametrize("compose", COMPOSE_FILES, ids=lambda path: path.parent.name)
def test_every_compose_service_uses_the_log_cap(compose: Path) -> None:
    """A service added later without the reference would log without limit."""
    services = _services(compose)
    https = ["caddy"] if compose == COMPOSE_FILES[1] else []

    assert list(services) == ["benethos-lexware-office-mcp", "setup", *https]
    assert all("\n    logging: *logging\n" in block for block in services.values())


@pytest.mark.parametrize("compose", COMPOSE_FILES, ids=lambda path: path.parent.name)
def test_every_compose_port_is_published_on_the_loopback(compose: Path) -> None:
    """A bearer token guards against this machine's processes, not a network.

    Caddy's port is the one exception, and the one meant for other machines,
    see the next test.
    """
    services = _services(compose)
    services.pop("caddy", None)
    published = [
        port
        for block in services.values()
        for port in re.findall(r'^\s+- "([^"]*:\d+)"$', block, flags=re.MULTILINE)
    ]

    assert len(published) == 2
    assert all(port.startswith("127.0.0.1:") for port in published)


def test_only_caddy_reaches_the_network_and_only_with_https() -> None:
    """Behind its own profile, on 443 alone, with one capability added."""
    caddy = _services(COMPOSE_FILES[1])["caddy"]

    assert '\n    profiles: ["https"]\n' in caddy
    assert re.findall(r'^\s+- "([^"]*:\d+)"$', caddy, flags=re.MULTILINE) == [
        "${LXO_HTTPS_PORT:-443}:443"
    ]
    assert "\n    cap_add:\n      - NET_BIND_SERVICE\n    security_opt:" in caddy


def test_caddy_proxies_the_transport_and_nothing_else() -> None:
    """Only the MCP path, to the server's own port, never the interface."""
    caddyfile = (CONTAINERS / "production" / "Caddyfile").read_text(encoding="utf-8")

    assert "@mcp path /mcp /mcp/*" in caddyfile
    assert re.findall(r"reverse_proxy (\S+)", caddyfile) == [
        "benethos-lexware-office-mcp:8770"
    ]
    assert "8771" not in caddyfile
    assert "import tls-{$LXO_TLS:internal}" in caddyfile


def test_the_server_believes_forwarded_headers_from_caddy_alone() -> None:
    """The address in FORWARDED_ALLOW_IPS is Caddy's, in the https subnet."""
    text = COMPOSE_FILES[1].read_text(encoding="utf-8")
    caddy = _services(COMPOSE_FILES[1])["caddy"]
    trusted = re.findall(r'FORWARDED_ALLOW_IPS: "([\d.]+)"', text)
    address = re.search(r"ipv4_address: ([\d.]+)", caddy)
    subnet = re.search(r"- subnet: ([\d.]+)\.0/24", text)

    assert address and subnet
    assert trusted == [address.group(1)]
    assert address.group(1).startswith(subnet.group(1) + ".")


@pytest.mark.parametrize("compose", COMPOSE_FILES, ids=lambda path: path.parent.name)
def test_setup_names_the_port_it_is_published_on(compose: Path) -> None:
    """The address in its log is what a person opens on this machine, and
    the port inside the container is not that one."""
    setup = _services(compose)["setup"]
    published = re.search(r'- "127\.0\.0\.1:(\$\{LXO_SETUP_PORT:-\d+\}):8771"', setup)

    assert published
    assert f'- --public-port\n      - "{published.group(1)}"' in setup


def _no_defaults(block: str) -> str:
    """A service block with ``${NAME:-default}`` read as ``${NAME}``.

    The two folders publish on ports of their own by design, so where a
    command names the published port, its default is the one difference.
    """
    return re.sub(r"\$\{(\w+):-[^}]*\}", r"${\1}", block) + "\n"


def test_development_and_production_run_the_server_alike() -> None:
    """The same settings pinned, so trying a change tries what runs.

    The comments explaining them live in the production file only.
    """
    development, production = (_services(path) for path in COMPOSE_FILES)

    for name in ("benethos-lexware-office-mcp", "setup"):
        for section in ("environment", "command", "volumes"):
            pattern = rf"^    {section}:\n((?:      .*\n)+)"
            ours = re.search(pattern, _no_defaults(development[name]), re.MULTILINE)
            theirs = re.search(pattern, _no_defaults(production[name]), re.MULTILINE)
            assert (ours and ours.group(1)) == (theirs and theirs.group(1)), (
                f"{name} differs in {section}"
            )


HARDENING = (
    "\n    read_only: true\n",
    "\n    tmpfs:\n      - /tmp\n",
    "\n    cap_drop:\n      - ALL\n",
    "\n    security_opt:\n      - no-new-privileges:true\n",
)


@pytest.mark.parametrize("compose", COMPOSE_FILES, ids=lambda path: path.parent.name)
def test_every_compose_service_is_hardened(compose: Path) -> None:
    """Nothing written but the volumes and /tmp, and no capability kept.

    Measured 2026-10-08 against a test account: the token, the policy, a
    restart on a changed .env, a download and its rendering all work so.
    """
    for name, block in _services(compose).items():
        missing = [line.strip() for line in HARDENING if line not in block + "\n"]
        assert not missing, f"{name} lacks {missing}"


def test_production_runs_the_published_image_at_the_named_version() -> None:
    services = _services(COMPOSE_FILES[1])
    image = "image: ghcr.io/benethos-hub/benethos-lexware-office-mcp:${LXO_VERSION:?"

    caddy = services.pop("caddy")
    assert "\n    image: caddy:2\n" in caddy
    assert all(image in block for block in services.values())
    assert all("build:" not in block for block in services.values())


def test_dependabot_reads_every_compose_file_with_an_image_it_can_raise() -> None:
    """A tag without a digest brings each fix within its line by a pull, and
    nobody hears of the next line unless Dependabot reads the file.

    An image built here or named through a variable is nothing it can raise,
    so a folder holding only those is not listed.
    """
    dependabot = (REPO / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    entry = dependabot.split('package-ecosystem: "docker-compose"', 1)[1]
    entry = entry.split("package-ecosystem", 1)[0]
    listed = set(re.findall(r'^\s+- "(/[^"]*)"$', entry, re.MULTILINE))

    raisable = set()
    for compose in COMPOSE_FILES:
        for block in _services(compose).values():
            image = re.search(r"^\s+image: (\S+)$", block, re.MULTILINE)
            if image and "build:" not in block and "${" not in image[1]:
                raisable.add("/" + compose.parent.relative_to(REPO).as_posix())

    assert listed == raisable == {"/containers/production"}


def test_development_builds_the_image_from_this_checkout() -> None:
    services = _services(COMPOSE_FILES[0])
    dockerfile = DOCKERFILE.relative_to(REPO).as_posix()

    assert all(f"dockerfile: {dockerfile}\n" in block for block in services.values())
    assert all("ghcr.io" not in block for block in services.values())


def test_development_and_production_keep_apart() -> None:
    """Two projects, so a trial never reaches the key, token or tools in use."""
    names = [
        re.search(r"^name: (\S+)$", path.read_text(encoding="utf-8"), re.MULTILINE)
        for path in COMPOSE_FILES
    ]

    assert [match and match.group(1) for match in names] == [
        "benethos-lexware-office-mcp-dev",
        # What the Compose file in the repository root was called, so the
        # volumes it made carry over.
        "benethos-lexware-office-mcp",
    ]


def test_the_readme_run_example_caps_the_log_as_well() -> None:
    readme = (REPO / "README.md").read_text(encoding="utf-8")

    assert "--log-opt max-size=10m --log-opt max-file=5" in readme


def test_the_allowed_hosts_example_is_the_compose_service(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The help named the service by the image's old name after both moved."""
    production = (CONTAINERS / "production" / "compose.yaml").read_text(
        encoding="utf-8"
    )
    found = re.search(r'LXO_MCP_ALLOWED_HOSTS: "([^"]+)"', production)
    assert found, "production names its own host"

    with pytest.raises(SystemExit):
        cli.main(["--help"])

    assert f"example {found.group(1)}" in " ".join(capsys.readouterr().out.split())


# -- the MCP Registry entry --------------------------------------------------

# An entry cannot be changed once it is published, so whatever is wrong in it
# stays wrong until the next release. The registry checks it against the
# packages only at that moment, and nothing else reads these files together.
REGISTRY_ENTRY = REPO / ".github" / "publish" / "mcp-registry" / "server.json"


def _entry() -> dict[str, Any]:
    entry: dict[str, Any] = json.loads(REGISTRY_ENTRY.read_text(encoding="utf-8"))
    return entry


def _package(registry_type: str) -> dict[str, Any]:
    [package] = [p for p in _entry()["packages"] if p["registryType"] == registry_type]
    return package


def _project() -> dict[str, Any]:
    import tomllib

    pyproject = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    project: dict[str, Any] = pyproject["project"]
    return project


def _owner() -> str:
    url = _entry()["repository"]["url"]
    found = re.fullmatch(r"https://github\.com/([\w.-]+)/[\w.-]+", url)
    assert found, f"{url} is not a GitHub repository"
    return found.group(1)


def test_the_registry_entry_is_named_in_the_owners_namespace() -> None:
    """The workflow's identity may write io.github.<owner>/* and nothing else."""
    assert _entry()["name"] == f"io.github.{_owner()}/{_project()['name']}"


def test_the_registry_entry_describes_the_package_as_pypi_does() -> None:
    description = _entry()["description"]

    assert description == _project()["description"]
    assert len(description) <= 100, "the registry refuses a longer description"


def test_the_registry_entry_points_at_the_published_packages() -> None:
    """The names publish.yml uploads under, and the image without a version."""
    pypi, oci = _package("pypi"), _package("oci")
    version = __version__
    image = f"ghcr.io/{_owner()}/{_project()['name']}:{version}"

    assert pypi["identifier"] == _project()["name"]
    assert oci["identifier"] == image
    # The registry refuses both on an image: the tag carries the version.
    assert "version" not in oci
    assert "registryBaseUrl" not in oci


def test_the_ownership_proofs_name_the_entry() -> None:
    """Once in the README PyPI shows, once as a label in the image.

    The registry wants the name followed by a space, a line end or the end of
    a comment, so a full stop after it would fail the release.
    """
    name = _entry()["name"]
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    labels = re.findall(
        r'LABEL io\.modelcontextprotocol\.server\.name="([^"]+)"',
        DOCKERFILE.read_text(encoding="utf-8"),
    )

    assert re.findall(r"mcp-name: (\S+?)(?=\s|-->)", readme) == [name]
    assert labels == [name]


def test_the_image_entry_mounts_the_volumes_setup_writes_to() -> None:
    """Without them each start gets empty volumes, and no tool is offered.

    The names are the ones the README's `setup` command mounts, so what the
    configuration interface saves is what a client's container reads.
    """
    volume = re.search(
        r"^VOLUME (\[.*\])$", DOCKERFILE.read_text(encoding="utf-8"), re.M
    )
    assert volume, "the image declares its volumes"
    declared = json.loads(volume.group(1))
    mounts = [
        a["value"]
        for a in _package("oci")["runtimeArguments"]
        if a["name"] == "--volume"
    ]
    readme = (REPO / "README.md").read_text(encoding="utf-8")

    assert [m.split(":", 1)[1] for m in mounts] == declared
    assert all(f"-v {m}" in readme for m in mounts)


def test_the_image_entry_runs_over_stdio() -> None:
    """The image starts the HTTP transport unless it is told otherwise."""
    oci = _package("oci")

    assert oci["transport"] == {"type": "stdio"}
    assert {"type": "named", "name": "--transport", "value": "stdio"} in oci[
        "packageArguments"
    ]


def test_the_registry_entry_asks_for_no_environment_variables() -> None:
    """A variable a client sets beats the .env, which `setup` could then not change."""
    assert all("environmentVariables" not in p for p in _entry()["packages"])


def test_the_registry_job_publishes_after_every_package() -> None:
    """The registry checks each package of the entry when it takes it."""
    head = _publish_job("mcp-registry")

    assert "needs: [pypi-publish, ghcr-publish, mcpb-bundle]" in head
    assert "!github.event.release.prerelease" in head
    assert "      contents: read\n      id-token: write" in head
    assert {p["registryType"] for p in _entry()["packages"]} == {"pypi", "oci", "mcpb"}


def test_the_registry_icons_are_files_in_this_repository() -> None:
    """A client fetches them from main, so each has to be there by that path.

    The PNG is rendered from the SVG in `assets/brand/` by
    `assets/render_icon.py`, and its declared size is the one it has.
    """
    raw = f"https://raw.githubusercontent.com/{_owner()}/lexware-office-mcp/main/"
    icons = {icon["mimeType"]: icon for icon in _entry()["icons"]}

    assert set(icons) == {"image/svg+xml", "image/png"}
    for icon in icons.values():
        assert icon["src"].startswith(raw)
        assert (REPO / icon["src"].removeprefix(raw)).is_file(), icon["src"]

    png = (REPO / icons["image/png"]["src"].removeprefix(raw)).read_bytes()
    width, height = int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert icons["image/png"]["sizes"] == [f"{width}x{height}"]


# The bundle is a release asset, and the registry accepts only the GitHub
# pattern /owner/repo/releases/download/<tag>/<file> for it, so the entry
# names the file of this very release. Its hash exists only once the release
# has built it: the committed entry holds zeros, and the organisation's
# mcp-registry action writes the real one.
PLACEHOLDER = "0" * 64


def test_the_bundle_entry_is_this_releases_asset() -> None:
    version = __version__
    bundle = _package("mcpb")

    assert bundle["identifier"] == (
        f"https://github.com/{_owner()}/lexware-office-mcp/releases/download/"
        f"v{version}/{_project()['name']}-{version}.mcpb"
    )
    assert bundle["transport"] == {"type": "stdio"}
    assert "registryBaseUrl" not in bundle


def test_the_bundle_entry_holds_the_placeholder() -> None:
    """A real hash in the committed file would be the previous release's."""
    assert _package("mcpb")["fileSha256"] == PLACEHOLDER


def test_the_bundle_file_name_is_the_one_the_workflow_uploads() -> None:
    """The mcpb action attaches <name>-<version>.mcpb, the entry names it."""
    name = _publish_steps("mcpb-bundle").split("\n          name: ", 1)[1].split()[0]
    version = __version__

    assert _package("mcpb")["identifier"].endswith(f"/{name}-{version}.mcpb")


WINDOWED = ("mcp", "httpx", "pydantic", "platformdirs", "pypdfium2", "jinja2")


def _pyproject() -> dict[str, Any]:
    import tomllib

    return tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))


def test_every_runtime_dependency_stays_inside_a_patch_window() -> None:
    """The auto-update extension and uvx install the newest versions allowed.

    A patch may reach them untested. A minor waits until it was checked and a
    release raised the window, so a new requirement without one fails here.
    """
    requirements = _pyproject()["project"]["dependencies"]
    names = sorted(re.split(r"[~<>=!\[ ]", r, maxsplit=1)[0] for r in requirements)
    assert names == sorted(WINDOWED)
    for name in WINDOWED:
        pattern = rf"{name}~=\d+\.\d+\.\d+"
        assert [r for r in requirements if re.fullmatch(pattern, r)], name


def test_the_sdk_in_development_shares_the_window_of_the_runtime() -> None:
    """mcp[cli] in dev must not resolve another SDK than the server declares."""
    [runtime] = [
        r for r in _pyproject()["project"]["dependencies"] if r.startswith("mcp")
    ]
    dev = _pyproject()["project"]["optional-dependencies"]["dev"]
    assert runtime.replace("mcp", "mcp[cli]", 1) in dev


def _dependabot_uv() -> str:
    """The uv entry of dependabot.yml, as far as the next ecosystem."""
    text = (REPO / ".github/dependabot.yml").read_text(encoding="utf-8")
    return text.split('package-ecosystem: "uv"', 1)[1].split("package-ecosystem", 1)[0]


def test_dependabot_keeps_the_patch_windows() -> None:
    """Left to itself it takes this project for a library and widens the range.

    Its description matches PyPI, which is how Dependabot tells, and a range
    over two minors is no patch window any more.
    """
    assert 'versioning-strategy: "increase-if-necessary"' in _dependabot_uv()


def test_dependabot_proposes_each_windowed_package_alone() -> None:
    """Each of their minors needs its own check, so none comes in a group."""
    excluded = re.search(r"exclude-patterns: \[(.*)\]", _dependabot_uv())
    assert excluded
    assert sorted(re.findall(r'"([^"]+)"', excluded[1])) == sorted(WINDOWED)
