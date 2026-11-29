"""Build a pinned research candidate from an allowlisted committed revision."""

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import tarfile
import uuid


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--tag", default="campus-phase07-" + uuid.uuid4().hex[:12])
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    root = pathlib.Path(
        subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"], text=True
        ).strip()
    )
    revision = subprocess.check_output(
        ["git", "rev-parse", args.revision + "^{commit}"], cwd=root, text=True
    ).strip()
    scratch = root / ".venv"
    scratch.mkdir(exist_ok=True)
    suffix = uuid.uuid4().hex
    context = scratch / ("phase07-context-" + suffix)
    context.mkdir()
    archive = scratch / ("phase07-source-" + suffix + ".tar")
    subprocess.run(
        [
            "git",
            "archive",
            "--format=tar",
            "-o",
            str(archive),
            revision,
            "--",
            "app",
            "migrations",
            "alembic.ini",
            "requirements.txt",
        ],
        cwd=root,
        check=True,
    )
    with tarfile.open(archive) as source:
        source.extractall(context, filter="data")
    for target, source_path in (
        ("Dockerfile", "benchmarks/phase07/Dockerfile"),
        (".dockerignore", "benchmarks/phase05/.dockerignore"),
    ):
        (context / target).write_bytes(
            subprocess.check_output(
                ["git", "show", revision + ":" + source_path], cwd=root
            )
        )
    assert {p.name for p in context.iterdir()} <= {
        "Dockerfile",
        ".dockerignore",
        "app",
        "migrations",
        "alembic.ini",
        "requirements.txt",
    }
    command = [
        "docker",
        "build",
        "--platform",
        "linux/amd64",
        "--progress",
        "plain",
        "--tag",
        args.tag,
        str(context),
    ]
    log = scratch / ("phase07-build-" + suffix + ".log")
    with log.open("w", encoding="utf-8") as sink:
        result = subprocess.run(
            command, stdout=sink, stderr=subprocess.STDOUT, text=True
        )
    record = {
        "revision": revision,
        "tag": args.tag,
        "platform": "linux/amd64",
        "base_digest": "sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64",
        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "requirements_sha256": hashlib.sha256(
            (context / "requirements.txt").read_bytes()
        ).hexdigest(),
        "dockerfile_sha256": hashlib.sha256(
            (context / "Dockerfile").read_bytes()
        ).hexdigest(),
        "build_exit": result.returncode,
    }
    if result.returncode == 0:
        data = json.loads(
            subprocess.check_output(["docker", "image", "inspect", args.tag], text=True)
        )[0]
        record.update(image_id=data["Id"], size_bytes=data["Size"])
    if args.output:
        pathlib.Path(args.output).write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(record, indent=2))
    print("Build log and allowlisted context retained under .venv for inspection.")
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
