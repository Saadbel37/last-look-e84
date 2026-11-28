import argparse
import os
from pathlib import Path
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = ROOT / "firmware"
BUILD = ROOT / ".build"
CORE = tuple(FIRMWARE / "src" / name for name in (
    "desk_diff.c", "room_fsm.c", "sensor_hal.c", "protocol_json.c",
))
EXE = ".exe" if os.name == "nt" else ""


def build_arm_core():
    compiler = shutil.which("arm-none-eabi-gcc")
    if not compiler:
        compiler = next(iter(sorted((BUILD / "arm").glob(f"*/bin/arm-none-eabi-gcc{EXE}"))), None)
    if not compiler:
        raise SystemExit("Arm GCC not found. Put arm-none-eabi-gcc on PATH.")
    BUILD.mkdir(exist_ok=True)
    output = BUILD / "last-look-cortex-m33.o"
    subprocess.run(
        [compiler, "-mcpu=cortex-m33", "-mthumb", "-std=c99", "-ffreestanding", "-Os",
         "-Wall", "-Wextra", "-Wpedantic", "-Werror", "-I", FIRMWARE / "include",
         "-nostdlib", "-r", *CORE, "-o", output],
        check=True,
    )
    subprocess.run(
        [Path(compiler).with_name("arm-none-eabi-size" + EXE), output], check=True,
    )
    print(f"{output} (relocatable ARM code, not a flash image)")


def find_mtb_tools(tools_dir):
    env = os.environ.copy()
    if tools_dir is None and (configured := env.get("CY_TOOLS_PATHS")):
        candidate = Path(configured)
        if candidate.is_dir():
            tools_dir = candidate
    if tools_dir is None:
        home = Path.home() / "ModusToolbox"
        candidates = [
            path for path in home.glob("tools_*")
            if all(part.isdecimal() for part in path.name[6:].split("."))
            and (path / "project-creator" / ("project-creator-cli" + EXE)).is_file()
        ]
        if candidates:
            tools_dir = max(candidates, key=lambda path: tuple(int(n) for n in path.name[6:].split(".")))
    if tools_dir:
        tools_dir = tools_dir.resolve()
        project_creator = tools_dir / "project-creator" / ("project-creator-cli" + EXE)
        if not project_creator.is_file():
            raise SystemExit(f"No ModusToolbox Project Creator in {tools_dir}")
        if os.name == "nt":
            shell = tools_dir / "modus-shell"
            env["PATH"] = os.pathsep.join(map(str, (shell / "bin", shell / "usr" / "bin", env["PATH"])))
        env["CY_TOOLS_PATHS"] = tools_dir.as_posix()
    else:
        project_creator = shutil.which("project-creator-cli")
    make = shutil.which("make", path=env["PATH"])
    if not project_creator or not make:
        raise SystemExit(
            "ModusToolbox Project Creator and GNU make are required for an E84 flash image. "
            "Install the Infineon tools package and GCC Arm, or pass --tools-dir to an installed tools_X.Y."
        )
    return project_creator, make, env


def verify_hex(path):
    data = eof = False
    with path.open(encoding="ascii") as image:
        for line in image:
            line = line.strip()
            if not line:
                continue
            if eof or not line.startswith(":"):
                raise ValueError(f"Unexpected record in {path}")
            record = bytes.fromhex(line[1:])
            if len(record) < 5 or len(record) != record[0] + 5 or sum(record) % 256:
                raise ValueError(f"Invalid record length or checksum in {path}")
            data |= record[3] == 0 and record[0] > 0
            eof = record == bytes.fromhex("00000001ff")
    if not data or not eof:
        raise ValueError(f"No data or end-of-file record in {path}")


def build_mtb(board, tools_dir, workspace):
    project_creator, make, env = find_mtb_tools(tools_dir)
    workspace = workspace.resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    name = f"last-look-{board.lower()}"
    app = workspace / name
    marker = app / ".last-look-generated"
    if not app.exists():
        subprocess.run(
            [project_creator, "--board-id", f"KIT_PSE84_EVAL_{board}",
             "--app-id", "mtb-example-psoc-edge-hello-world", "--user-app-name", name,
             "--target-dir", workspace.as_posix()],
            cwd=workspace, env=env, check=True,
        )
        marker.touch()
    elif not marker.is_file():
        raise SystemExit(f"Refusing to overwrite an existing project: {app}. Choose another --workspace.")

    cm33 = app / "proj_cm33_ns"
    if not (cm33 / "retarget_io_init.c").is_file() or not (app / "Makefile").is_file():
        raise SystemExit(f"The official Hello World project is incomplete: {app}")
    board_sources = tuple(FIRMWARE / "e84" / name for name in ("main.c", "room_board.c", "room_board.h"))
    for path in (*board_sources, *CORE, *sorted((FIRMWARE / "include").glob("*.h"))):
        shutil.copyfile(path, cm33 / path.name)

    subprocess.run([make, "build", "TOOLCHAIN=GCC_ARM", "CONFIG=Release"], cwd=app, env=env, check=True)
    combined = app / "build" / "app_combined.hex"
    verify_hex(combined)
    BUILD.mkdir(exist_ok=True)
    output = BUILD / f"{name}.hex"
    shutil.copyfile(combined, output)
    print(f"{output} (KIT_PSE84_EVAL_{board}; not flashed)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Last Look for the Infineon PSOC Edge E84")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--board", choices=("EPC2", "EPC4"))
    target.add_argument("--core-only", action="store_true", help="Compile Cortex-M33 objects without ModusToolbox")
    parser.add_argument("--tools-dir", type=Path, help="Override the installed ModusToolbox tools_X.Y directory")
    parser.add_argument("--workspace", type=Path, default=BUILD / "mtb", help="Generated vendor project directory")
    args = parser.parse_args()
    try:
        if args.core_only:
            build_arm_core()
        else:
            build_mtb(args.board, args.tools_dir, args.workspace)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"E84 build failed: {error}\n")
