import os
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / ".build"


def compiler():
    if os.environ.get("CC"):
        return [os.environ["CC"]]
    bundled = BUILD / "toolchain" / "ziglang" / ("zig.exe" if os.name == "nt" else "zig")
    zig = bundled if bundled.is_file() else shutil.which("zig")
    for candidate in ("cc", "gcc", "clang"):
        if executable := shutil.which(candidate):
            return [executable]
    if zig:
        return [zig, "cc"]
    sys.exit("No C compiler found. Install GCC, Clang or Zig, or set CC to a compiler path.")


if __name__ == "__main__":
    BUILD.mkdir(exist_ok=True)
    firmware = ROOT / "firmware"
    output = BUILD / ("room-sim.exe" if os.name == "nt" else "room-sim")
    subprocess.run(
        [*compiler(), "-std=c99", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
         "-O2", "-I", firmware / "include", *sorted((firmware / "src").glob("*.c")),
         "-o", output],
        check=True,
    )
    print(output)
