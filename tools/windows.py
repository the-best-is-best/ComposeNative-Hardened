"""Windows x64 native runtime. Run offline in a VS x64 developer shell."""
import argparse
import sys
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import zipfile

from sources import INPUTS, ROOT, LOCKFILE, LOCK, REFERENCE, digest, require, verify
from check_svg import check as check_svg

SKIA = Path("skia-m156-6416302ae5")
BRIDGE = Path("skiko-a2806950de0731a17849c7d472a0724b8d0a208a")
EXPAT = Path("libexpat-" + LOCK["expat"]["commit"]) / "expat"
DLL = Path("skiko-windows-x64.dll")
ARCHIVES = [k for k, v in LOCK["inputs"].items() if v["kind"] == "archive"]
NOTICES = [k for k, v in LOCK["inputs"].items() if v["kind"] == "notice"]
PATCHED = Path("SkXMLParser-patched.cpp")
LIB = Path("exp/libexpatMT.lib")


def extract(inputs):
    for name in ARCHIVES:
        if name.endswith(".xz"):
            with tarfile.open(inputs / name) as archive:
                archive.extractall(filter="data")
        else:
            with zipfile.ZipFile(inputs / name) as archive:
                if name == "skia-src.zip":
                    # Skip unrelated sources and symlinks, including fontations' Cargo.toml.
                    for item in archive.namelist():
                        if item.endswith((".h", ".hpp", "LICENSE", "SkXMLParser.cpp")):
                            archive.extract(item)
                else:
                    archive.extractall("skia" if name.startswith("Skia-") else ".")


def patch_parser():
    original = SKIA / "src/xml/SkXMLParser.cpp"
    require(digest(original) == LOCK["originalParser"], "Unexpected Skia XML source")
    directory = (Path.cwd() / SKIA).relative_to(ROOT).as_posix()
    run("git", "-C", ROOT, "apply", "--no-index", "--directory=" + directory, ROOT / LOCK["patch"]["file"])
    require(digest(original) == LOCK["patchedParser"], "Patch output mismatch")
    shutil.copyfile(original, PATCHED)


def run(*args):
    subprocess.run(args, check=True)


def build():
    run("cmake", "-S", EXPAT, "-B", LIB.parent, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
        "-DEXPAT_SHARED_LIBS=OFF", "-DEXPAT_MSVC_STATIC_CRT=ON", "-DEXPAT_BUILD_TOOLS=OFF",
        "-DEXPAT_BUILD_EXAMPLES=OFF", "-DEXPAT_BUILD_TESTS=OFF", "-DEXPAT_BUILD_DOCS=OFF")
    run("cmake", "--build", LIB.parent, "--target", "expat")
    # Pinned fork's NativeTasksConfiguration.kt and CommonTasksConfiguration.kt.
    base = BRIDGE / "skiko/src"
    common = base / "commonMain/cpp/common"
    native = base / "nativeJsMain/cpp"
    paths = """
        include include/third_party/vulkan include/core include/gpu include/effects include/pathops
        include/utils include/codec include/svg modules/jsonreader modules/skottie/include
        modules/skparagraph/include modules/skshaper/include modules/skunicode/include modules/sksg/include
        modules/svg/include third_party/externals/harfbuzz/src third_party/icu
        third_party/externals/icu/source/common
    """.split()
    defines = """
        SK_ALLOW_STATIC_GLOBAL_INITIALIZERS=1 SK_FORCE_DISTANCE_FIELD_TEXT=0 SK_GAMMA_APPLY_TO_A8
        SK_GAMMA_SRGB SK_SCALAR_TO_FLOAT_EXCLUDED SK_SUPPORT_GPU=1 SK_GANESH SK_GL
        SK_SHAPER_HARFBUZZ_AVAILABLE SK_UNICODE_AVAILABLE SK_SHAPER_UNICODE_AVAILABLE
        SK_SUPPORT_OPENCL=0 SK_USING_THIRD_PARTY_ICU U_DISABLE_RENAMING=0 U_DISABLE_VERSION_SUFFIX=1
        U_HAVE_LIB_SUFFIX=1 U_LIB_SUFFIX_C_NAME=_skiko NDEBUG SK_BUILD_FOR_WIN _CRT_SECURE_NO_WARNINGS
        _HAS_EXCEPTIONS=0 WIN32_LEAN_AND_MEAN NOMINMAX SK_DIRECT3D SK_ANGLE SK_VULKAN
    """.split()
    flags = ["cl", "/nologo", "/c", "/O2", "/Zc:inline", "/std:c++20", "/MT", "/utf-8",
             *["/D" + d for d in defines], f"/I{native}", f"/I{common}/include", "/Iskia",
             *["/Iskia/" + p for p in paths]]
    run(*flags, f"/I{SKIA}", f"/I{EXPAT}/lib", "/DXML_STATIC", PATCHED)
    sources = sorted(p for root in (common, native) for p in root.rglob("*") if p.suffix in (".cc", ".cpp"))
    # Two distinct SVGCanvas translation units implement different exports.
    canvas = native / "common/svg/SVGCanvas.cc"
    sources.remove(canvas)
    run(*flags, "/DSKIKO_WINDOWS_DLL", "/FoSVGCanvasKt.obj", canvas)
    run(*flags, "/DSKIKO_WINDOWS_DLL", "/MP2", *sources)
    system = "Advapi32 gdi32 Dwmapi ole32 Propsys shcore Shlwapi user32 opengl32 winmm d3d12 d3dcompiler dxgi"
    libs = sorted(Path("skia/out/Release-windows-x64").glob("*.lib"))
    # Supply both replacements first. skia.lib also contains the old objects.
    run("link", "/nologo", "/dll", "/incremental:no", "/Brepro", "/opt:icf", "/opt:ref",
        "/map:skiko.map", f"/out:{DLL}", "/include:XML_ExpatVersion",
        "/export:uloc_getDefault_skiko", "/export:uloc_toLanguageTag_skiko",
        *[p.stem + ".obj" for p in sources], PATCHED.with_suffix(".obj"), "SVGCanvasKt.obj",
        LIB, *[p for p in libs if p.name != "expat.lib"], *[d + ".lib" for d in system.split()])


def verify_map(symbols):
    for old in ("expat.xml", "xml.SkXMLParser.obj", "XML_SetHashSalt", "expat:xml"):
        require(old not in symbols, f"Unexpected old object or symbol {old}")
    require(re.search(r" \?parse@SkXMLParser[^\n]* SkXMLParser-patched\.obj$", symbols, re.M),
            "Missing patched parser")
    for name in ("XML_ExpatVersion", "XML_ParserCreate_MM", "XML_Parse", "XML_ParseBuffer",
                 "XML_SetEntityDeclHandler", "XML_StopParser", "writeRandomBytes_rand_s"):
        require(re.search(rf" {name} +[^\n]* libexpatMT:", symbols), f"Missing static implementation {name}")


def surface(dll):
    def dump(option):
        return subprocess.check_output(["dumpbin", "/nologo", option, dll], text=True)
    exports = re.findall(r"^\s*(\d+)\s+[\dA-F]+\s+[\dA-F]{8}\s+(\S+)", dump("/exports"), re.M)
    imports = re.findall(r"^ +(\S+\.dll)\s*$", dump("/dependents"), re.M | re.I)
    return exports, set(imports)


def notices(inputs, folder=Path("notices")):
    folder.mkdir()
    for name in NOTICES:
        shutil.copyfile(inputs / name, folder / name)
    for path in (BRIDGE / "LICENSE", BRIDGE / "NOTICE", SKIA / "LICENSE", EXPAT / "COPYING",
                 SKIA / "modules/skcms/LICENSE", SKIA / "third_party/wuffs/LICENSE",
                 *Path("skia").rglob("COPYING"), *Path("skia").rglob("LICENSE*")):
        shutil.copyfile(path, folder / "-".join(path.parts))
    (folder / "CHANGES.txt").write_text(
        f"Expat source (unmodified): https://github.com/libexpat/libexpat/commit/{LOCK['expat']['commit']}\n"
        "Includes upstream fixes " + ", ".join(LOCK["expat"]["fixes"]) + ".\n"
        "Private ComposeNative review build. Skia SkXMLParser.cpp modified to let Expat 2.11.0 "
        "generate the hash salt. Native bindings recompiled with MSVC.\n"
        "Wuffs v0.3 C library. Copyright 2017 The Wuffs Authors. Apache License 2.0.\n"
        "See spirv-cross.txt for the Apache License 2.0 text.\n"
        "This software is based in part on the work of the Independent JPEG Group.\n",
        encoding="utf-8")
    return sorted(folder.iterdir())


def check_reference(folder):
    manifest = folder / "manifest.json"
    require(digest(manifest) == LOCK["referenceManifest"], "Wrong reference manifest")
    record = json.loads(manifest.read_text(encoding="utf-8"))
    require(record["held"] is True, "Missing review hold")
    for name, expected in record["files"].items():
        require(digest(folder / name) == expected, f"Reference mismatch: {name}")
    require(digest(folder / PATCHED) == LOCK["patchedParser"], "Reference adapter mismatch")
    require(digest(folder / DLL) == REFERENCE["expectedDll"], "Reference DLL mismatch")


def check_binary(folder, pin=LOCK):
    candidate = folder / DLL
    require(digest(candidate) == pin["expectedDll"], "Unexpected DLL, hold for independent review")
    verify_map((folder / "skiko.map").read_text(encoding="utf-8", errors="replace"))
    expected, old_imports = surface(INPUTS / "stock.dll")
    exports, imports = surface(candidate)
    require(len(exports) == 970 and exports == expected, "Export or ordinal mismatch")
    require(imports and imports <= old_imports, "Unexpected DLL dependencies")
    require(re.findall(rb"expat_[\d.]+", candidate.read_bytes()) == [b"expat_2.11.0"], "Expat identity")
    check_svg(candidate)
    print(len(exports), "matching exports and ordinals,", len(imports), "imported DLLs")
    return {"exports": len(exports), "imports": sorted(imports), "sha256": digest(candidate)}


def check_toolchain():
    pinned = LOCK["toolchain"]
    require(sys.platform == "win32" and os.getenv("VSCMD_ARG_TGT_ARCH") == "x64", "Use VS x64")
    require(".".join(map(str, sys.version_info[:2])) == pinned["python"], "Python version drift")
    require(os.getenv("VCToolsVersion") == pinned["msvc"], "MSVC version drift")
    require(os.getenv("WindowsSDKVersion", "").rstrip("\\") == pinned["sdk"], "SDK version drift")
    for name in ("cmake", "ninja"):
        version = subprocess.check_output([name, "--version"], text=True).splitlines()[0].split()[-1]
        require(version == pinned[name], f"Unexpected {name} version {version}")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["verify", "prepare", "build", "stage"])
    args = cli.parse_args()
    verify()
    reference = INPUTS / "reference"
    if args.action in ("verify", "stage"):
        check_reference(reference)
        result = check_binary(reference, REFERENCE)
        if args.action == "stage":
            from stage import stage
            stage(reference, result)
        return
    check_toolchain()
    output = ROOT / "build" / (args.action + "-r" + str(LOCK["revision"]))
    output.mkdir(parents=True)
    os.chdir(output)
    extract(INPUTS)
    patch_parser()
    files = notices(INPUTS)
    icu = Path("skia/out/Release-windows-x64/icudtl.dat")
    require(digest(icu) == LOCK["expectedIcu"], "ICU data changed")
    print("Prepared", output, digest(PATCHED))
    if args.action == "prepare":
        return
    build()
    result = check_binary(output)
    record = {"held": True, "scope": "local source build", "coordinate": LOCK["coordinate"],
              "expat": LOCK["expat"], "lock": digest(LOCKFILE), "toolchain": LOCK["toolchain"], "binary": result,
              "recipe": digest(Path(__file__).resolve()),
              "files": {p.as_posix(): digest(p) for p in (DLL, LIB, PATCHED, Path("skiko.map"), icu, *files)}}
    Path("review.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print("Held DLL", digest(DLL))


if __name__ == "__main__":
    main()
