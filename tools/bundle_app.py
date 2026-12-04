#!/usr/bin/env python3
"""Builds zig-out/Fyke.app: the SwiftUI client, the fyke binary, the fonts and the icon.

    python3 tools/bundle_app.py             builds the app
    python3 tools/bundle_app.py --install   also copies it to /Applications
    python3 tools/bundle_app.py --release   builds for both Mac processors and also writes
                                            zig-out/Fyke-<version>-macos.zip

The app holds no data. Feeds and settings live in ~/.fyke, so replacing the app
keeps both.
"""
import pathlib, plistlib, shutil, subprocess, sys, tempfile

root = pathlib.Path(__file__).resolve().parent.parent
identifier = "local.fyke.app"
version = (root / "VERSION").read_text().strip()


def run(*command):
    """Runs quietly. A failure prints what the command said: Swift reports compile errors
    on standard output."""
    done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if done.returncode:
        sys.exit(f"{done.stdout}\n{' '.join(map(str, command))} failed with status {done.returncode}")


def make_icon(target):
    with tempfile.TemporaryDirectory() as temp:
        source = pathlib.Path(temp) / "icon.png"
        run("swift", root / "tools/gen_icon.swift", root / "gui/Fonts", source)
        iconset = pathlib.Path(temp) / "AppIcon.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale, suffix in ((1, ""), (2, "@2x")):
                pixels = str(size * scale)
                run("sips", "-z", pixels, pixels, source, "--out", iconset / f"icon_{size}x{size}{suffix}.png")
        run("iconutil", "-c", "icns", iconset, "-o", target)


release = "--release" in sys.argv


def build_programs():
    """The paths of `fyke` and the app's own program. A release holds both processor
    types in each, so that one download runs on every Mac that runs macOS 15."""
    swift = ["swift", "build", "-c", "release", "--package-path", root / "gui"]
    if release:
        swift += ["--arch", "arm64", "--arch", "x86_64"]
        slices = []
        for cpu in ("aarch64", "x86_64"):
            prefix = root / "zig-out/universal" / cpu
            run("zig", "build", "-Drelease", f"-Dtarget={cpu}-macos", "--prefix", prefix)
            slices.append(prefix / "bin/fyke")
        fyke = root / "zig-out/universal/fyke"
        run("lipo", "-create", *slices, "-output", fyke)
    else:
        run("zig", "build", "-Drelease")
        fyke = root / "zig-out/bin/fyke"
    run(*swift)
    shown = subprocess.run([*swift, "--show-bin-path"], check=True, capture_output=True, text=True)
    return fyke, pathlib.Path(shown.stdout.strip()) / "Reader"


fyke, reader = build_programs()

app = root / "zig-out/Fyke.app"
shutil.rmtree(app, ignore_errors=True)
macos = app / "Contents/MacOS"
resources = app / "Contents/Resources"
macos.mkdir(parents=True)
resources.mkdir()
shutil.copy(reader, macos / "Reader")
shutil.copy(fyke, macos / "fyke")
shutil.copytree(root / "gui/Fonts", resources / "Fonts")
make_icon(resources / "AppIcon.icns")
with open(app / "Contents/Info.plist", "wb") as out:
    plistlib.dump({
        # The page viewer shows what a browser would, and some sites are plain http.
        "NSAppTransportSecurity": {"NSAllowsArbitraryLoadsInWebContent": True},
        "CFBundleName": "Fyke",
        "CFBundleDisplayName": "Fyke",
        "CFBundleIdentifier": identifier,
        "CFBundleExecutable": "Reader",
        "CFBundleIconFile": "AppIcon",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": version,
        "CFBundleVersion": version,
        "LSApplicationCategoryType": "public.app-category.news",
        "LSMinimumSystemVersion": "15.0",
        "NSHighResolutionCapable": True,
    }, out)
# Ad-hoc signed, so that macOS will run it on the machine that built it.
run("codesign", "--force", "--deep", "--sign", "-", app)

if release:
    archive = root / f"zig-out/Fyke-{version}-macos.zip"
    archive.unlink(missing_ok=True)
    # ditto keeps the permissions and the signature, which a plain zip tool may not.
    run("ditto", "-c", "-k", "--keepParent", app, archive)
    print(archive)

if "--install" in sys.argv:
    # An app installed under the earlier name would otherwise stay beside the new one.
    shutil.rmtree("/Applications/rss_.app", ignore_errors=True)
    target = pathlib.Path("/Applications/Fyke.app")
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(app, target, symlinks=True)
    print(target)
else:
    print(app)
