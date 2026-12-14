#!/usr/bin/env python3
"""Project orchestration: every command runs inside the Docker image unless --local is set.

    ./dev.py image                  build the Docker image
    ./dev.py build -p clang-debug   configure + build
    ./dev.py test -p gcc-debug -s asan-ubsan   sanitizer build (own build dir)
    ./dev.py configure -D WARNINGS_AS_ERRORS=OFF   extra cache variables
    ./dev.py test                   configure + build + ctest
    ./dev.py run -- arg1 arg2       build and run bin/app
    ./dev.py format | format-check | tidy | cppcheck
    ./dev.py ci                     build, test, format-check, tidy
    ./dev.py shell                  interactive shell in the container
    ./dev.py clean
"""

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMAGE = os.environ.get("DEV_IMAGE", "cpp-project-template:dev")
DEFAULT_PRESET = "gcc-debug"


class Runner:
    def __init__(self, local: bool, dry_run: bool):
        self.local = local
        self.dry_run = dry_run

    def _docker_prefix(self, interactive: bool) -> list[str]:
        cmd = ["docker", "run", "--rm", "-v", f"{ROOT}:/workdir", "-w", "/workdir"]
        cmd += ["--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp"]
        cmd += ["-e", "CCACHE_DIR=/workdir/.cache/ccache"]
        if interactive and sys.stdin.isatty() and sys.stdout.isatty():
            cmd.append("-it")
        return cmd + [IMAGE]

    def run(self, cmd: list[str], interactive: bool = False) -> None:
        full = cmd if self.local else self._docker_prefix(interactive) + cmd
        print("+", shlex.join(full), flush=True)
        if self.dry_run:
            return
        if not self.local:
            ensure_image()
        result = subprocess.run(full, cwd=ROOT, check=False)
        if result.returncode != 0:
            sys.exit(result.returncode)


def ensure_image() -> None:
    inspect = subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True, check=False)
    if inspect.returncode != 0:
        build_image()


def build_image() -> None:
    cmd = ["docker", "build", "-t", IMAGE, str(ROOT)]
    print("+", shlex.join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def preset_names() -> list[str]:
    data = json.loads((ROOT / "CMakePresets.json").read_text())
    return [p["name"] for p in data["configurePresets"] if not p.get("hidden")]


SANITIZERS = {
    "asan": ["USE_ASAN"],
    "ubsan": ["USE_UBSAN"],
    "asan-ubsan": ["USE_ASAN", "USE_UBSAN"],
    "tsan": ["USE_TSAN"],
}


def build_dir(args) -> str:
    """Each preset/sanitizer combination gets its own directory."""
    suffix = f"-{args.sanitizer}" if args.sanitizer else ""
    return f"build/{args.preset}{suffix}"


def configure(r: Runner, args) -> None:
    cmd = ["cmake", "--preset", args.preset, "-B", build_dir(args)]
    for var in SANITIZERS.get(args.sanitizer, []):
        cmd.append(f"-D{var}=ON")
    cmd += [f"-D{d}" for d in args.define]
    r.run(cmd)


def build(r: Runner, args, target: str | None = None) -> None:
    configure(r, args)
    cmd = ["cmake", "--build", build_dir(args)]
    if target:
        cmd += ["--target", target]
    r.run(cmd)


def test(r: Runner, args) -> None:
    build(r, args)
    r.run(["ctest", "--test-dir", build_dir(args), "--output-on-failure"])


def main() -> None:
    presets = preset_names()
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-p", "--preset", choices=presets, default=DEFAULT_PRESET, help="CMake preset")
    common.add_argument("-s", "--sanitizer", choices=list(SANITIZERS), help="enable sanitizer(s); separate build dir")
    common.add_argument("-D", dest="define", action="append", default=[], metavar="VAR=VALUE",
                        help="extra CMake cache variable (persists in that build dir's cache)")
    common.add_argument("--local", action="store_true", help="run on the host instead of in Docker")
    common.add_argument("-n", "--dry-run", action="store_true", help="only print the commands")

    parser = argparse.ArgumentParser(description="Project orchestration (Docker by default).")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_text in [
        ("image", "build the Docker image"),
        ("configure", "cmake --preset"),
        ("build", "configure + build"),
        ("test", "configure + build + ctest"),
        ("run", "build and run bin/app (arguments after --)"),
        ("format", "clang-format in place"),
        ("format-check", "fail if formatting differs"),
        ("tidy", "clang-tidy"),
        ("cppcheck", "cppcheck"),
        ("ci", "build, test, format-check, tidy"),
        ("shell", "interactive shell in the container"),
        ("clean", "remove the build dir (or all of build/ with --all)"),
    ]:
        p = sub.add_parser(name, parents=[common], help=help_text)
        if name == "build":
            p.add_argument("-t", "--target", help="build only this target")
        if name == "run":
            p.add_argument("args", nargs=argparse.REMAINDER)
        if name == "clean":
            p.add_argument("--all", action="store_true")

    args = parser.parse_args()
    r = Runner(args.local, args.dry_run)
    cmd = args.command

    if cmd == "image":
        if not args.dry_run:
            build_image()
    elif cmd == "configure":
        configure(r, args)
    elif cmd == "build":
        build(r, args, args.target)
    elif cmd == "test":
        test(r, args)
    elif cmd == "run":
        build(r, args, "app")
        extra = args.args[1:] if args.args[:1] == ["--"] else args.args
        r.run([f"{build_dir(args)}/bin/app", *extra])
    elif cmd in ("format", "format-check", "tidy", "cppcheck"):
        build(r, args, cmd)
    elif cmd == "ci":
        test(r, args)
        for target in ("format-check", "tidy"):
            build(r, args, target)
    elif cmd == "shell":
        r.run(["bash"], interactive=True)
    elif cmd == "clean":
        target = ROOT / "build" if args.all else ROOT / build_dir(args)
        print("+ rm -rf", target)
        if not args.dry_run:
            shutil.rmtree(target, ignore_errors=True)


if __name__ == "__main__":
    main()
