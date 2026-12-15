"""CI wrapper checks using only synthetic tests."""

import os
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest

from scripts import run_parallel_tests as wrapper


@pytest.fixture
def stage_commands(monkeypatch, tmp_path):
    basetemp = tmp_path / "pytest"
    commands = {}

    def run_stage(name, command, *, accept_no_tests):
        assert accept_no_tests
        commands[name] = command
        return wrapper.StageResult(name, 0, {"passed": 1})

    def invoke(*pytest_arguments, workers="2"):
        monkeypatch.setattr(
            sys,
            "argv",
            ["run_parallel_tests.py", "-n", workers, "--basetemp", str(basetemp), *pytest_arguments],
        )
        assert wrapper.main() == 0
        assert list(commands) == ["parallel-safe", "timing-sensitive"]
        return basetemp, commands

    monkeypatch.setattr(wrapper, "_run_stage", run_stage)
    return invoke


@pytest.mark.parametrize("workers", ["2", "auto"])
def test_default_stage_commands(stage_commands, workers):
    passthrough = ["tests/test_example.py", "-q", "-o", "addopts="]
    basetemp, commands = stage_commands(*passthrough, workers=workers)
    common = [sys.executable, "-m", "pytest"]
    assert commands["parallel-safe"] == [
        *common,
        "-m", "not timing_sensitive",
        "-n", str(os.cpu_count() or 1) if workers == "auto" else workers,
        "--dist", "load",
        "--maxschedchunk", "1",
        f"--basetemp={basetemp / 'parallel-safe'}",
        f"--junitxml={basetemp / 'junit-parallel-safe.xml'}",
        *passthrough,
    ]
    assert commands["timing-sensitive"] == [
        *common,
        "-m", "timing_sensitive",
        "-p", "no:xdist",
        f"--basetemp={basetemp / 'timing-sensitive'}",
        f"--junitxml={basetemp / 'junit-timing-sensitive.xml'}",
        *passthrough,
    ]


@pytest.mark.parametrize(
    ("overrides", "defaults"),
    [
        (["--dist=loadscope"], ["--maxschedchunk", "1"]),
        (["--maxschedchunk=5"], ["--dist", "load"]),
        (["--dist", "worksteal", "--maxschedchunk", "4"], []),
    ],
)
def test_scheduling_overrides_are_parallel_only(stage_commands, overrides, defaults):
    passthrough = ["-q", "tests/test_example.py", "--", "--maxschedchunk=7"]
    basetemp, commands = stage_commands(*overrides, *passthrough)
    assert commands["parallel-safe"][7:] == [
        *defaults,
        f"--basetemp={basetemp / 'parallel-safe'}",
        f"--junitxml={basetemp / 'junit-parallel-safe.xml'}",
        *overrides,
        *passthrough,
    ]
    assert commands["timing-sensitive"][7:] == [
        f"--basetemp={basetemp / 'timing-sensitive'}",
        f"--junitxml={basetemp / 'junit-timing-sensitive.xml'}",
        *passthrough,
    ]


@pytest.mark.parametrize(
    "junit_arguments",
    [["--junitxml=chosen.xml"], ["--junitxml", "chosen.xml"], ["--junit-xml=chosen.xml"]],
)
def test_caller_junit_path_is_forwarded_once(stage_commands, junit_arguments):
    _, commands = stage_commands(*junit_arguments)
    for command in commands.values():
        assert command[-len(junit_arguments):] == junit_arguments
        assert not any(
            argument.partition("=")[0] in {"--junitxml", "--junit-xml"}
            for argument in command[:-len(junit_arguments)]
        )


def test_wrapper_runs_both_stages_and_writes_junit(tmp_path):
    config = tmp_path / "pytest.ini"
    config.write_text(
        "[pytest]\naddopts = -p xdist\nmarkers = timing_sensitive: serial test\n",
        encoding="utf-8",
    )
    parallel_test = tmp_path / "test_parallel.py"
    parallel_test.write_text(
        "import os\n\ndef test_parallel():\n    assert 'PYTEST_XDIST_WORKER' in os.environ\n",
        encoding="utf-8",
    )
    timing_test = tmp_path / "test_timing.py"
    timing_test.write_text(
        "import os\nimport pytest\n\n" "@pytest.mark.timing_sensitive\ndef test_timing():\n"
        "    assert 'PYTEST_XDIST_WORKER' not in os.environ\n",
        encoding="utf-8",
    )
    basetemp = tmp_path / "stages"
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST_")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    result = subprocess.run(
        [
            sys.executable, "-B", str(wrapper.ROOT / "scripts/run_parallel_tests.py"),
            "-n", "2", "--basetemp", str(basetemp),
            "-c", str(config), "--noconftest", "-o", f"cache_dir={tmp_path / 'cache'}",
            "-q", str(parallel_test), str(timing_test),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    for stage, test_name in [("parallel-safe", "test_parallel"), ("timing-sensitive", "test_timing")]:
        report = ET.parse(basetemp / f"junit-{stage}.xml")
        suite, = report.findall("./testsuite")
        assert suite.attrib["tests"] == "1"
        assert all(suite.attrib[outcome] == "0" for outcome in ("errors", "failures", "skipped"))
        assert [case.attrib["name"] for case in suite.findall("testcase")] == [test_name]
