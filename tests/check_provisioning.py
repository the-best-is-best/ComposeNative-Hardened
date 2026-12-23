"""Run the real bridge against disposable Maven inputs. No compiler or linker tasks requested."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from sources import LOCK, digest, require


def check(gradle, project, task, failure=None):
    result = subprocess.run([gradle, "--offline", "--max-workers=1", "-p", project,
                             "--console=plain", task], text=True, errors="replace",
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if (result.returncode == 0 if failure else result.returncode != 0) or (failure and failure not in result.stdout):
        raise RuntimeError(result.stdout[-1800:])


def run(gradle):
    sample = ROOT / "sample"
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as temp:
        project = Path(temp)
        settings = (sample / "settings.gradle.kts").read_text(encoding="utf-8")
        settings = settings.replace("../bridge", "../../bridge").replace("../build/native-repository", "fixture")
        (project / "settings.gradle.kts").write_text(settings, encoding="utf-8")
        for file in ("build.gradle.kts", "gradle.properties"):
            shutil.copyfile(sample / file, project / file)
        repo = project / "fixture"
        shutil.copytree(ROOT / "build/native-repository", repo)
        version = LOCK["coordinate"].split(":")[2]
        dll, = repo.rglob(f"skiko-runtime-{version}-windows-x64.dll")
        data, = repo.rglob(f"skiko-runtime-{version}-icu.dat")
        original = dll.read_bytes()
        output = project / "build/bin/mingwX64/debugTest"
        output.mkdir(parents=True)
        for name in ("skiko-windows-x64.dll", "icudtl.dat"):
            (output / name).write_bytes(b"stale")
        check(gradle, project, "provisionDebugTestMingwX64")
        require(digest(output / "skiko-windows-x64.dll") == LOCK["expectedDll"], "Stale DLL")
        require(digest(output / "icudtl.dat") == LOCK["expectedIcu"], "Stale data")
        print("PASS stale test outputs replaced")
        shutil.copyfile(ROOT / "inputs/stock.dll", dll)
        check(gradle, project, "provisionDebugExecutableMingwX64", "Unexpected SHA-256 for " + dll.name)
        print("PASS vendor DLL rejected")
        dll.write_bytes(original)
        data.write_bytes(b"mismatched ICU")
        check(gradle, project, "provisionReleaseExecutableMingwX64", "Unexpected SHA-256 for " + data.name)
        print("PASS incorrect release data rejected")
        dll.unlink()
        check(gradle, project, "provisionDebugTestMingwX64", "Could not find " + dll.name)
        print("PASS missing runtime rejected despite previous valid output")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gradle", default="gradle")
    run(parser.parse_args().gradle)
