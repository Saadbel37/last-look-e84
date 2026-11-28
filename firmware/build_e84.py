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


def _patch_display_project(app):
    cm55 = app / "proj_cm55"
    lv_conf = cm55 / "include" / "lv_conf.h"
    main_c = cm55 / "source" / "main.c"
    if not lv_conf.is_file() or not main_c.is_file():
        raise SystemExit(f"The official LVGL display project is incomplete: {app}")

    # Copy portable C99 core, room_board, and Last Look 4.3" LVGL kiosk into CM55.
    sources = (
        *CORE,
        FIRMWARE / "e84" / "room_board.c",
        FIRMWARE / "e84_display" / "last_look_lvgl.c",
    )
    headers = (
        *sorted((FIRMWARE / "include").glob("*.h")),
        FIRMWARE / "e84" / "room_board.h",
        FIRMWARE / "e84_display" / "last_look_lvgl.h",
    )
    for path in sources:
        shutil.copyfile(path, cm55 / "source" / path.name)
    for path in headers:
        shutil.copyfile(path, cm55 / "include" / path.name)

    # Enable native LVGL v9.5 QR code generator and large kiosk fonts in lv_conf.h.
    conf_text = lv_conf.read_text(encoding="utf-8")
    for macro in ("LV_USE_QRCODE", "LV_FONT_MONTSERRAT_32", "LV_FONT_MONTSERRAT_48"):
        old_line = f"#define {macro} 0"
        new_line = f"#define {macro} 1"
        if old_line in conf_text:
            conf_text = conf_text.replace(old_line, new_line, 1)
        elif new_line not in conf_text:
            raise ValueError(f"Expected {macro} in {lv_conf}")
    lv_conf.write_text(conf_text, encoding="utf-8")

    # Replace Infineon's music demo with Last Look's 4.3" Room Kiosk UI in CM55 main.c.
    main_text = main_c.read_text(encoding="utf-8")
    if '#include "last_look_lvgl.h"' not in main_text:
        main_text = main_text.replace('#include "lvgl.h"', '#include "lvgl.h"\n#include "last_look_lvgl.h"', 1)
    if "lv_demo_music();" in main_text:
        main_text = main_text.replace("lv_demo_music();", "last_look_lvgl_init();", 1)
    elif "last_look_lvgl_init();" not in main_text:
        raise ValueError(f"Could not locate lv_demo_music() hook in {main_c}")
    # Keep tick delay capped at 20 ms so KitProg3 UART commands stay instant.
    delay_line = "vTaskDelay(pdMS_TO_TICKS(time_till_next));"
    capped_delay = "vTaskDelay(pdMS_TO_TICKS(time_till_next > 20U ? 20U : time_till_next));"
    if delay_line in main_text:
        main_text = main_text.replace(delay_line, capped_delay, 1)
    main_c.write_text(main_text, encoding="utf-8")


def build_mtb(board, tools_dir, workspace, display=False):
    project_creator, make, env = find_mtb_tools(tools_dir)
    workspace = workspace.resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    suffix = "-display" if display else ""
    app_id = "mtb-example-psoc-edge-gfx-lvgl-demo" if display else "mtb-example-psoc-edge-hello-world"
    name = f"last-look-{board.lower()}{suffix}"
    app = workspace / name
    marker = app / ".last-look-generated"
    if not app.exists():
        subprocess.run(
            [project_creator, "--board-id", f"KIT_PSE84_EVAL_{board}",
             "--app-id", app_id, "--user-app-name", name,
             "--target-dir", workspace.as_posix()],
            cwd=workspace, env=env, check=True,
        )
        marker.touch()
    elif not marker.is_file():
        raise SystemExit(f"Refusing to overwrite an existing project: {app}. Choose another --workspace.")

    if display:
        _patch_display_project(app)
    else:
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
    mode_tag = "4.3\" LVGL Display + UART" if display else "CM33 UART + LED"
    print(f"{output} (KIT_PSE84_EVAL_{board}, {mode_tag}; not flashed)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Last Look for the Infineon PSOC Edge E84")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--board", choices=("EPC2", "EPC4"))
    target.add_argument("--core-only", action="store_true", help="Compile Cortex-M33 objects without ModusToolbox")
    parser.add_argument(
        "--display",
        action="store_true",
        help="Build the 4.3\" 800x480 MIPI-DSI LVGL touchscreen kiosk (CM55 + QR code + UART)",
    )
    parser.add_argument("--tools-dir", type=Path, help="Override the installed ModusToolbox tools_X.Y directory")
    parser.add_argument("--workspace", type=Path, default=BUILD / "mtb", help="Generated vendor project directory")
    args = parser.parse_args()
    try:
        if args.core_only:
            build_arm_core()
        else:
            build_mtb(args.board, args.tools_dir, args.workspace, display=args.display)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"E84 build failed: {error}\n")
