#!/usr/bin/env python3
"""No-accession Nextflow/Conda task-runtime smoke for the Phase II runner."""

import argparse
import csv
import json
import os
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from validate_phase_ii_metadata import NextflowMetadataRunner, sha256_file, write_override_config


def validate_task_runtime_observations(observed, root):
    root = pathlib.Path(root)
    conda_prefix = pathlib.Path(observed["CONDA_PREFIX"])
    task_python = pathlib.Path(observed["command_v_python"])
    sys_executable = pathlib.Path(observed["sys_executable"])
    launcher_python = root / "conda-launcher-bin/python"
    assert conda_prefix.parent == root / "conda-cache" and conda_prefix.name.startswith("env-")
    assert task_python == conda_prefix / "bin/python"
    assert sys_executable.parent == conda_prefix / "bin" and sys_executable.name.startswith("python")
    assert task_python.resolve() == sys_executable.resolve()
    assert task_python.resolve() != launcher_python.resolve()
    path_entries = observed["PATH"].split(os.pathsep)
    assert path_entries[0] == str(conda_prefix / "bin")
    assert str(root / "conda-launcher-bin") in path_entries[1:]
    assert observed["python_version"] == "3.9.5"
    assert observed["cgi_file"].endswith("/lib/python3.9/cgi.py")
    assert observed["task_attempt"] == "1"


def run_static_contract_tests():
    root = pathlib.Path("/synthetic/runtime-smoke")
    target = root / "conda-cache/env-contract"
    observed = {"CONDA_PREFIX":str(target), "command_v_python":str(target / "bin/python"),
                "sys_executable":str(target / "bin/python"),
                "PATH":os.pathsep.join([str(target / "bin"),str(root / "host-runtime-bin"),
                                         str(root / "conda-launcher-bin")]),
                "python_version":"3.9.5", "cgi_file":str(target / "lib/python3.9/cgi.py"),
                "task_attempt":"1"}
    validate_task_runtime_observations(observed, root)
    launcher_fallback = dict(observed, command_v_python=str(root / "conda-launcher-bin/python"),
                             sys_executable=str(root / "conda-launcher-bin/python"))
    try:
        validate_task_runtime_observations(launcher_fallback, root)
    except AssertionError:
        pass
    else:
        raise AssertionError("launcher Python accepted as task runtime")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-root")
    parser.add_argument("--tool-root")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        run_static_contract_tests()
        print("PASS: task-runtime path-identity contract and launcher-fallback rejection")
        return
    if not args.smoke_root or not args.tool_root:
        parser.error("--smoke-root and --tool-root are required unless --self-test is used")
    root = pathlib.Path(args.smoke_root)
    root.mkdir()
    runner = NextflowMetadataRunner(args.tool_root)
    runner.probe(root)
    _, executables, workflow_env, provenance = runner.prepared
    fixture = root / "fixture"
    fixture.mkdir()
    workflow = fixture / "main.nf"
    workflow_text = '''nextflow.enable.dsl=2

process TASK_RUNTIME_SMOKE {
    label 'error_retry'
    conda 'conda-forge::python=3.9.5'

    output:
    path 'runtime.tsv'

    script:
    """
    task_python="\\$(command -v python)"
    task_python_executable="\\$(python -c 'import sys; print(sys.executable)')"
    task_python_version="\\$(python -c 'import sys; print(".".join(map(str, sys.version_info[:3])))')"
    task_cgi_file="\\$(python -c 'import cgi; print(cgi.__file__)')"
    printf 'field\\tvalue\\n' > runtime.tsv
    printf 'PATH\\t%s\\n' "\\$PATH" >> runtime.tsv
    printf 'CONDA_PREFIX\\t%s\\n' "\\${CONDA_PREFIX:-}" >> runtime.tsv
    printf 'CONDA_SHLVL\\t%s\\n' "\\${CONDA_SHLVL:-}" >> runtime.tsv
    printf 'CONDA_DEFAULT_ENV\\t%s\\n' "\\${CONDA_DEFAULT_ENV:-}" >> runtime.tsv
    printf 'command_v_python\\t%s\\n' "\\$task_python" >> runtime.tsv
    printf 'sys_executable\\t%s\\n' "\\$task_python_executable" >> runtime.tsv
    printf 'python_version\\t%s\\n' "\\$task_python_version" >> runtime.tsv
    printf 'cgi_file\\t%s\\n' "\\$task_cgi_file" >> runtime.tsv
    printf 'task_attempt\\t${task.attempt}\\n' >> runtime.tsv

    test -n "\\${CONDA_PREFIX:-}"
    case "\\$CONDA_PREFIX" in
        __EXPECTED_CACHE__/env-*) ;;
        *) echo "TASK_RUNTIME_CONDA_PREFIX_INVALID: \\$CONDA_PREFIX" >&2; exit 96 ;;
    esac
    test -n "\\$task_python"
    test -n "\\$task_python_executable"
    case "\\$task_python" in
        "\\$CONDA_PREFIX/bin/python") ;;
        *) echo "TASK_RUNTIME_COMMAND_PYTHON_INVALID: \\$task_python" >&2; exit 97 ;;
    esac
    case "\\$task_python_executable" in
        "\\$CONDA_PREFIX"/bin/python*) ;;
        *) echo "TASK_RUNTIME_SYS_EXECUTABLE_INVALID: \\$task_python_executable" >&2; exit 98 ;;
    esac
    test "\\$(readlink -f "\\$task_python")" = "\\$(readlink -f "\\$task_python_executable")"
    test "\\$task_python_version" = "3.9.5"
    test "${task.attempt}" = "1"
    """
}

workflow { TASK_RUNTIME_SMOKE() }
'''.replace("__EXPECTED_CACHE__", (root / "conda-cache").as_posix())
    workflow.write_text(workflow_text, encoding="utf-8", newline="\n")
    assert not re.search(r"\b(?:GSE|GSM|SRX|SRR)[0-9]+\b", workflow_text)
    override, override_sha = write_override_config(root, args.tool_root, "TASK_RUNTIME_SMOKE")
    trace = root / "smoke.trace.tsv"
    command = [str(executables["nextflow"]), "-c", str(override), "run", str(workflow),
               "-with-conda", "-work-dir", str(root / "nextflow-work"), "-with-trace", str(trace)]
    (root / "smoke.command.json").write_text(json.dumps(command, indent=2) + "\n")
    start, end, code = runner.execute_nextflow(command, root, root / "smoke.stdout.log",
                                               root / "smoke.stderr.log")
    (root / "smoke.exit_code.txt").write_text(str(code) + "\n")
    if code:
        raise SystemExit(code)
    outputs = list((root / "nextflow-work").glob("*/*/runtime.tsv"))
    assert len(outputs) == 1
    shutil.copy2(outputs[0], root / "task_runtime.tsv")
    with (root / "task_runtime.tsv").open(newline="") as handle:
        observed = {row["field"]:row["value"] for row in csv.DictReader(handle, delimiter="\t")}
    validate_task_runtime_observations(observed, root)
    with trace.open(newline="") as handle:
        task_rows = [row for row in csv.DictReader(handle, delimiter="\t") if "TASK_RUNTIME_SMOKE" in row["name"]]
    assert len(task_rows) == 1 and task_rows[0]["status"] == "COMPLETED" and task_rows[0]["attempt"] == "1"
    assert sorted(path.name for path in (root / "host-runtime-bin").iterdir()) == ["conda", "date", "java"]
    assert not (root / "host-runtime-bin/python").exists()
    assert sorted(path.name for path in (root / "conda-launcher-bin").iterdir()) == ["python"]
    result = {"state":"PASS", "start_utc":start, "end_utc":end, "override_sha256":override_sha,
              "workflow_path_sha256":provenance["workflow_path_sha256"],
              "conda_launcher_shim":provenance["conda_launcher_shim"],
              "conda_launcher_target":provenance["conda_launcher_python"],
              "conda_launcher_target_source":provenance["conda_launcher_target_source"],
              "trace_status":task_rows[0]["status"], "trace_attempt":task_rows[0]["attempt"], **observed}
    (root / "smoke_summary.json").write_text(json.dumps(result, indent=2) + "\n")
    forbidden = ("*.fastq", "*.fastq.gz", "*.fq", "*.fq.gz", "*.sra", "*.bam", "*.cram")
    assert not any(path for pattern in forbidden for path in root.rglob(pattern))
    assert not (root / "formal").exists()
    evidence_paths = [override, workflow, trace, root / "smoke.command.json", root / "smoke.exit_code.txt",
                      root / "smoke.stdout.log", root / "smoke.stderr.log", root / "task_runtime.tsv",
                      root / "smoke_summary.json"]
    evidence_paths.extend(path for name in (".command.run", ".command.sh", ".command.log", ".command.out",
                                            ".command.err", ".exitcode")
                          for path in (outputs[0].parent / name,) if path.is_file())
    inventory = [{"path":path.relative_to(root).as_posix(), "bytes":path.stat().st_size,
                  "sha256":sha256_file(path)} for path in evidence_paths]
    (root / "smoke_inventory.json").write_text(json.dumps(inventory, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
