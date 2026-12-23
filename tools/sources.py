"""Validate the locked upstream inputs offline. Fetch only missing files on explicit request."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import tomllib
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "inputs"
LOCKFILE = ROOT / "sources.lock.json"
LOCK = json.loads(LOCKFILE.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git(repo, *args):
    return subprocess.check_output(["git", "--no-lazy-fetch", "-C", repo, *args], text=True).strip()


def fetch_missing():
    INPUTS.mkdir(exist_ok=True)
    (ROOT / "upstream").mkdir(exist_ok=True)
    for name, spec in LOCK["refs"].items():
        repo = ROOT / "upstream" / name
        if not repo.exists():
            args = ["git", "-c", "credential.helper=", "clone", "--filter=blob:none", "--no-checkout",
                    "--single-branch", "--branch", spec["tag"], "--origin", "upstream", spec["origin"], repo]
            subprocess.run(args, check=True)
            require(git(repo, "rev-parse", "HEAD") == spec["commit"], "Tag moved")
            git(repo, "config", "remote.upstream.pushurl", "DISABLED")
            git(repo, "config", "core.autocrlf", "false")
            for cmd in (["sparse-checkout", "set", *spec["sparse"]], ["checkout", "--detach", spec["commit"]]):
                subprocess.run(["git", "-C", repo, "-c", "credential.helper=", *cmd], check=True)
    for name, spec in LOCK["inputs"].items():
        target = INPUTS / name
        if target.exists():
            continue
        with urllib.request.urlopen(spec["url"], timeout=90) as response:
            data = response.read()
        if spec["url"].endswith("?format=TEXT"):
            data = base64.b64decode(data, validate=True)
        require(hashlib.sha256(data).hexdigest() == spec["sha256"], f"Download changed: {name}")
        with target.open("xb") as f:
            f.write(data)


def check_history(name, spec):
    repo = ROOT / "upstream" / name
    require(git(repo, "remote", "get-url", "upstream") == spec["origin"], f"Wrong origin: {name}")
    require(git(repo, "rev-parse", "--is-shallow-repository") == "false", "Shallow history")
    for ref in ("HEAD", "refs/tags/" + spec["tag"] + "^{commit}"):
        require(git(repo, "rev-parse", ref) == spec["commit"], f"Wrong revision: {name}")
    require(not git(repo, "status", "--porcelain"), f"Dirty upstream: {name}")
    for original, copy in spec["licenses"].items():
        expected = LOCK["licenses"][copy]
        require(digest(repo / original) == digest(ROOT / "licenses" / copy) == expected, "Notice changed")
    print(name, spec["commit"], git(repo, "rev-list", "--count", "HEAD"), "commits")


def verify_bindings():
    # Compare the compiled input trees to Git objects without materializing remote blobs.
    repo = ROOT / "upstream/skiko"
    roots = ("skiko/src/nativeJsMain/cpp", "skiko/src/commonMain/cpp/common")
    rows = git(repo, "ls-tree", "-r", "HEAD", *roots).splitlines()
    blobs = {row.split("\t")[1]: row.split()[2] for row in rows}
    commit = LOCK["refs"]["skiko"]["commit"]
    with zipfile.ZipFile(INPUTS / "skiko.zip") as z:
        require(z.comment.decode() == commit, "Wrong bindings revision")
        prefix = "skiko-" + commit + "/"
        members = {p.removeprefix(prefix) for p in z.namelist() if not p.endswith("/")}
        selected = {p for p in members if p.startswith(tuple(root + "/" for root in roots))}
        require(selected and selected == set(blobs), "Bindings file list differs from upstream")
        for name, expected in blobs.items():
            data = z.read(prefix + name)
            obj = b"blob %d\0" % len(data) + data
            require(hashlib.sha1(obj).hexdigest() == expected, f"Git blob mismatch: {name}")
    print(len(blobs), "binding files matched upstream Git objects")


REFERENCE_FILE = ROOT / "reference.lock.json"
require(digest(REFERENCE_FILE) == "e064b2bdc7681ce6bf15b0a64647ae8cb29e50a5029a7a1925c90a33eed9a9d3",
        "Changed historical reference lock")
REFERENCE = json.loads(REFERENCE_FILE.read_text(encoding="utf-8"))


def verify_expat(archive, commit):
    with zipfile.ZipFile(archive) as z:
        require(z.comment.decode() == commit, "Wrong Expat revision")
        prefix = f"libexpat-{commit}/expat/"
        for name in ("COPYING", "lib/xmlparse.c", "lib/xmltok.c", "lib/xmlrole.c"):
            require(z.getinfo(prefix + name).file_size > 0, "Missing Expat input")


def verify():
    for name, spec in LOCK["refs"].items():
        check_history(name, spec)
    for name, spec in LOCK["inputs"].items():
        require(digest(INPUTS / name) == spec["sha256"], f"Input changed: {name}")
    require(digest(ROOT / LOCK["patch"]["file"]) == LOCK["patch"]["sha256"], "Patch changed")
    catalog = ROOT / "upstream/compose-desktop-native/gradle/libs.versions.toml"
    versions = tomllib.loads(catalog.read_text(encoding="utf-8"))["versions"]
    for key, value in LOCK["versions"].items():
        require(versions[key] == value, f"Catalog mismatch: {key}")
    props = (ROOT / "upstream/skiko/skiko/gradle.properties").read_text(encoding="utf-8")
    tag, sha = LOCK["upstreamTags"]["https://github.com/JetBrains/skia.git"]
    require("dependencies.skia=" + tag in props.splitlines(), "Skia pin drift")
    with zipfile.ZipFile(INPUTS / "skia-src.zip") as z:
        require(z.comment.decode() == sha, "Wrong Skia source revision")
    verify_expat(INPUTS / "expat-r3.zip", LOCK["expat"]["commit"])
    verify_bindings()
    print("Source lock", digest(LOCKFILE))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-missing", action="store_true")
    if parser.parse_args().fetch_missing:
        fetch_missing()
    verify()
