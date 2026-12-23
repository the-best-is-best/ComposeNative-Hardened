"""Stage the held Windows classifier in a private file repository. No global Maven writes."""
import hashlib
import io
import json
import tempfile
import zipfile
from pathlib import Path

from sources import REFERENCE as LOCK, REFERENCE_FILE as LOCKFILE, ROOT, digest, require


def layout():
    group, module, version, artifact = LOCK["coordinate"].split(":")
    require(group == "local.composenative.hardened" and module == "skiko-runtime"
            and artifact == "windows-x64@dll", "Unexpected publication identity")
    return Path(*group.split(".")) / module / version, f"{module}-{version}", group, module, version


def payload(reference, binary):
    _, prefix, group, module, version = layout()
    manifest = json.loads((reference / "manifest.json").read_text(encoding="utf-8"))
    files = {name: reference / name for name in manifest["files"] if name.startswith("notices/")}
    files.update({"licenses/" + name: ROOT / "licenses" / name for name in LOCK["licenses"]})
    files["sources.lock.json"] = LOCKFILE
    files[LOCK["patch"]["file"]] = ROOT / LOCK["patch"]["file"]
    files["imported-manifest.json"] = reference / "manifest.json"
    files["imported-review.json"] = reference / "review.json"
    info = {"held": True, "source": "reused private Windows reference", "lockSha256": digest(LOCKFILE),
            "coordinate": LOCK["coordinate"], "binary": binary,
            "tools": {p.name: digest(p) for p in sorted((ROOT / "tools").glob("*.py"))}}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, path in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(name), path.read_bytes())
        z.writestr(zipfile.ZipInfo("review.json"), json.dumps(info, indent=2, sort_keys=True) + "\n")
    pom = f"""<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>{group}</groupId>
  <artifactId>{module}</artifactId>
  <version>{version}</version>
  <packaging>pom</packaging>
  <name>ComposeNative Hardened Windows runtime (private review)</name>
  <description>Explicit windows-x64 DLL classifier only. See the review ZIP for notices.</description>
</project>
"""
    dll = (reference / "skiko-windows-x64.dll").read_bytes()
    require(hashlib.sha256(dll).hexdigest() == binary["sha256"] == LOCK["expectedDll"], "DLL drift")
    result = {prefix + ".pom": pom.encode(), prefix + "-windows-x64.dll": dll,
              prefix + "-review.zip": buffer.getvalue()}
    for name, data in list(result.items()):
        result[name + ".sha256"] = (hashlib.sha256(data).hexdigest() + "\n").encode()
    return result


def compare(target, expected):
    require({p.name for p in target.iterdir()} == set(expected), "Staged artifact list changed")
    for name, data in expected.items():
        path = target / name
        require(not path.is_symlink() and path.read_bytes() == data, f"Staged file changed: {name}")


def stage(reference, binary):
    target = ROOT / "build/repository" / layout()[0]
    expected = payload(reference, binary)
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            folder = Path(tmp) / "new"
            folder.mkdir()
            for name, data in expected.items():
                (folder / name).write_bytes(data)
            compare(folder, expected)
            folder.rename(target)
    compare(target, expected)
    print("Verified held classifier", target)
