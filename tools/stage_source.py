"""Build a private, workspace-only Maven module from the verified Windows source build."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from sources import ROOT, LOCK, LOCKFILE, digest, require, verify
from windows import DLL, check_binary
from stage import compare

GROUP, MODULE, VERSION, CLASSIFIER = LOCK["coordinate"].split(":")
ICU = "skia/out/Release-windows-x64/icudtl.dat"


def stage_build():
    verify()
    source = ROOT / f"build/build-r{LOCK['revision']}"
    record = json.loads((source / "review.json").read_text(encoding="utf-8"))
    require(record["scope"] == "local source build" and record["held"] is True, "Expected held source build")
    require(record["lock"] == digest(LOCKFILE) and record["recipe"] == digest(ROOT / "tools/windows.py"),
            "Build recipe or input lock changed")
    require(record["coordinate"] == LOCK["coordinate"] and record["expat"] == LOCK["expat"],
            "Runtime or Expat provenance changed")
    require(record["files"]["SkXMLParser-patched.cpp"] == LOCK["patchedParser"], "XML adapter drift")
    require(record["toolchain"] == LOCK["toolchain"], "Toolchain drift")
    require(record["files"][ICU] == LOCK["expectedIcu"], "ICU pin mismatch")
    require(record["files"][str(DLL)] == LOCK["expectedDll"], "DLL pin mismatch")
    for path, sha in record["files"].items():
        require(digest(source / path) == sha, f"Source output changed: {path}")
    require(record["binary"] == check_binary(source), "Source binary evidence mismatch")
    target = ROOT / "build/native-repository" / Path(*GROUP.split(".")) / MODULE / VERSION
    prefix = f"{MODULE}-{VERSION}"
    files = {
        prefix + "-windows-x64.dll": (source / DLL).read_bytes(),
        prefix + "-icu.dat": (source / ICU).read_bytes(),
        prefix + ".pom": (f'<project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion>'
                          f'<groupId>{GROUP}</groupId><artifactId>{MODULE}</artifactId><version>{VERSION}</version>'
                          '<packaging>pom</packaging><name>Local native source review</name></project>\n').encode()
    }
    for name, data in list(files.items()):
        files[name + ".sha256"] = (hashlib.sha256(data).hexdigest() + "\n").encode()
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as tmp:
            folder = Path(tmp) / "new"
            folder.mkdir()
            for name, data in files.items():
                (folder / name).write_bytes(data)
            compare(folder, files)
            folder.rename(target)
    compare(target, files)
    print(f"Verified local source module {GROUP}:{MODULE}:{VERSION}")


if __name__ == "__main__":
    stage_build()
