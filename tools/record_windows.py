"""Collect a path-free record after the two visible sample checks. No binaries or raw logs."""
import json
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from sources import LOCK, LOCKFILE, ROOT, digest, require
from stage_source import GROUP, MODULE, VERSION

BUILD = ROOT / "build"
SAMPLE = ROOT / "sample/build"
BIN = SAMPLE / "bin/mingwX64"


def smoke(variant):
    data = json.loads((BUILD / f"{variant}-check.json").read_text(encoding="utf-8"))
    folder = BIN / variant
    require(data["variant"] == variant and data["exitCode"] == 0, "Wrong run")
    require(data["executableSha256"] == digest(folder / "NativeCanvas.exe"), "Executable drift")
    require(data["dataKresSha256"] == digest(folder / "data.kres"), "Resources changed")
    require(data["loadedDll"] == digest(folder / "skiko-windows-x64.dll") == LOCK["expectedDll"], "DLL drift")
    require(data["mappedIcu"] == digest(folder / "icudtl.dat") == LOCK["expectedIcu"], "ICU drift")
    require(data["jvmModulesObserved"] is False, "JVM runtime detected")
    require(data["rtlActionX"][1] > data["rtlActionX"][0], "No mirrored control")
    sizes = {}
    for key, expected in [("initialDraw", "LTR LIGHT 1.0 0"), ("beforeResize", "RTL DARK 1.25 0"),
                          ("afterResize", "RTL DARK 1.25 0"), ("finalDraw", "RTL DARK 1.25 5")]:
        fields = data[key].split()
        require(fields[:-2] == ("CANVAS DRAW " + expected).split(), f"Missing {key}")
        sizes[key] = list(map(int, fields[-2:]))
    require(sizes["beforeResize"] != sizes["afterResize"], "No resize")
    return {**{k: data[k] for k in ("executableSha256", "dataKresSha256", "loadedDll", "mappedIcu",
                                   "jvmModulesObserved", "rtlActionX", "exitCode")}, "drawSizes": sizes}


def main():
    source = BUILD / f"build-r{LOCK['revision']}"
    record = json.loads((source / "review.json").read_text(encoding="utf-8"))
    require(record["held"] and record["lock"] == digest(LOCKFILE), "Source record mismatch")
    require(record["recipe"] == digest(ROOT / "tools/windows.py"), "Build script changed")
    for path, expected in record["files"].items():
        require(digest(source / path) == expected, f"Changed native output: {path}")
    require(record["binary"]["sha256"] == LOCK["expectedDll"], "DLL pin mismatch")
    native = SAMPLE / "classes/kotlin/mingwX64/main/klib/NativeCanvas/default/manifest"
    require("compiler_version=2.4.21" in native.read_text(encoding="utf-8").splitlines(), "Sample compiler drift")
    require("id 'org.jetbrains.kotlin.jvm' version '2.4.21'" in
            (ROOT / "bridge/build.gradle").read_text(encoding="utf-8"), "Bridge compiler drift")
    matrix = json.loads((SAMPLE / "native-inputs.json").read_text(encoding="utf-8"))
    require(len(matrix) == 6 and all(k["compiler"] == "2.4.20" and k["target"] == "mingw_x64"
                                   and k["abi"] == k["metadata"] == "2.4.0" for k in matrix.values()),
            "Unexpected KLIB set")
    jar, = (ROOT / "bridge/build/libs").glob("*-hardened.2.jar")
    with ZipFile(jar) as archive:
        classes = [name.split("/")[-1] for name in archive.namelist()]
        require("ProvisionWindowsRuntime.class" in classes and "WindowsSkiaDllKt.class" not in classes,
                "Unexpected bridge implementation")
        require(archive.read("META-INF/compose-MIT.md") == (ROOT / "licenses/compose-MIT.md").read_bytes(),
                "Missing original MIT notice")
    suite, = (SAMPLE / "test-results/mingwX64Test").glob("*NativeImageTest*.xml")
    tests = ET.parse(suite).getroot()
    require(tests.get("tests") == "1" and all(tests.get(k) == "0" for k in ("failures", "errors", "skipped"))
            and tests.find("testcase").get("name").startswith("svgAndPngPixels"), "Pixel test failed")
    for name, key in (("skiko-windows-x64.dll", "expectedDll"), ("icudtl.dat", "expectedIcu")):
        require(digest(BIN / "debugTest" / name) == LOCK[key], "Test sidecar mismatch")
    apps = {v: smoke(v) for v in ("debugExecutable", "releaseExecutable")}
    require(apps["debugExecutable"]["executableSha256"] != apps["releaseExecutable"]["executableSha256"],
            "Identical variants")
    result = {
        "held": True, "target": "Windows x64", "inputLockSha256": record["lock"],
        "nativeToolchain": record["toolchain"], "sourceBuild": record["binary"],
        "nativeFiles": {p: record["files"][p] for p in
                        ["SkXMLParser-patched.cpp", "skiko.map", "exp/libexpatMT.lib"]},
        "runtime": f"{GROUP}:{MODULE}:{VERSION}", "bridgeJarSha256": digest(jar),
        "compose": "1.13.0", "maintainedKotlin": "2.4.21", "upstreamKlibs": matrix,
        "nativePixelTest": {"passed": 1, "testExeSha256": digest(BIN / "debugTest/test.exe")},
        "applications": apps,
        "scope": "Separate real client processes. Hashes identify these runs. No distribution approval."
    }
    path = ROOT / "evidence/windows-x64.json"
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("Verified Windows review record", digest(path))


if __name__ == "__main__":
    main()
