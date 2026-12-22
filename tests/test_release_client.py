"""Offline GitHub release policy and integrity checks."""
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"formation_fix_rcsa"))
import release_client as client


def row(tag,pre=False):
    name="FormationToolkit_"+tag[1:].split("-")[0]+"_Windows_x64.zip"
    return dict(tag_name=tag,prerelease=pre,assets=[dict(
        state="uploaded",name=name,size=3,
        browser_download_url=f"https://github.com/{client.REPO}/releases/download/{tag}/{name}",
        digest="sha256:"+hashlib.sha256(b"zip").hexdigest())])


class Updates(unittest.TestCase):
    def test_channels(self):
        releases=[row("v4.2.9"),row("v4.2.10"),row("v4.3.0-beta.1",True),dict(row("v5.0.0"),draft=True)]
        self.assertEqual(client.choose_release(releases,"STABLE")["tag"],"v4.2.10")
        self.assertEqual(client.choose_release(releases,"BETA")["tag"],"v4.3.0-beta.1")
        self.assertLess(client.version_key("v4.3.0-beta.1"),client.version_key("v4.3.0"))

    def test_metadata(self):
        for key,value in [("browser_download_url","https://example.org/test.zip"),
                          ("size",client.LIMIT+1),("name","GroundView.exe"),("digest",None)]:
            data=row("v4.2.9")
            data["assets"][0][key]=value
            with self.assertRaises(ValueError):
                client.choose_release([data],"STABLE")
        for url in ("http://github.com/path","https://github.com.example.org/asset","file:///tmp/file"):
            with self.assertRaises(ValueError):
                client.check_url(url)

    def test_integrity(self):
        info=client.choose_release([row("v4.2.9")],"STABLE")
        with tempfile.TemporaryDirectory() as temp:
            for i,data in enumerate((b"zip",b"bad",b"zi",b"zipX")):
                dest=Path(temp)/str(i)
                with patch.object(client,"request",return_value=io.BytesIO(data)):
                    if i:
                        with self.assertRaises(ValueError): client.download(info,dest)
                    else:
                        client.download(info,dest)
                        self.assertEqual(dest.read_bytes(),data)


if __name__=="__main__":
    unittest.main()
