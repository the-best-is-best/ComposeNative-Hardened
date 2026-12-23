"""Offline regression checks for the local artifact boundary."""
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from sources import INPUTS, LOCK, ROOT, digest
import stage
import windows


class FoundationTest(unittest.TestCase):
    def test_pinned_map_and_rejections(self):
        text = (INPUTS / "reference/skiko.map").read_text(encoding="utf-8", errors="replace")
        windows.verify_map(text)
        for bad in (text + " expat.xmltok.obj", text + " XML_SetHashSalt",
                    text.replace("libexpatMT:", "skia:"), text.replace("SkXMLParser-patched.obj", "old.obj")):
            with self.assertRaises(ValueError):
                windows.verify_map(bad)

    def test_reject_unpinned_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "manifest.json").write_text('{"held":true,"files":{}}')
            with self.assertRaisesRegex(ValueError, "manifest"):
                windows.check_reference(Path(tmp))

    def test_local_payload(self):
        folder, prefix, group, module, version = stage.layout()
        path = ROOT / "build/repository" / folder
        pom = ET.parse(path / (prefix + ".pom")).getroot()
        for key, value in (("groupId", group), ("artifactId", module), ("version", version)):
            self.assertEqual(pom.findtext("{*}" + key), value)
        self.assertEqual(digest(path / (prefix + "-windows-x64.dll")), LOCK["expectedDll"])
        with zipfile.ZipFile(path / (prefix + "-review.zip")) as z:
            for name in ("licenses/compose-MIT.md", "licenses/skiko-LICENSE", "licenses/skiko-NOTICE",
                         "notices/expat-2.11.0-COPYING", "sources.lock.json", LOCK["patch"]["file"]):
                self.assertTrue(z.read(name))
        for check in path.glob("*.sha256"):
            self.assertEqual(digest(check.with_suffix("")), check.read_text().strip())

    def test_detect_changed_or_extra_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "test.dll").write_bytes(b"stock")
            with self.assertRaisesRegex(ValueError, "file changed"):
                stage.compare(folder, {"test.dll": b"expected"})
            (folder / "extra").touch()
            with self.assertRaisesRegex(ValueError, "list changed"):
                stage.compare(folder, {"test.dll": b"stock"})


if __name__ == "__main__":
    unittest.main()
