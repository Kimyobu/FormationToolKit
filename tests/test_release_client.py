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

    def setUp(self):
        self.info=client.choose_release([row("v4.2.11")],"STABLE")
        self.enterContext(patch.object(client.time,"sleep"))

    @patch.object(client,"curl_metadata",side_effect=TimeoutError())
    def test_stable_fallback(self,curl):
        with patch.object(client,"metadata",side_effect=[TimeoutError(),(self.info,None)]) as read:
            self.assertEqual(client.fetch("STABLE"),self.info)
            self.assertEqual(read.call_args.args,(client.MANIFEST,))
        with patch.object(client,"metadata",side_effect=TimeoutError()) as read:
            with self.assertRaises(TimeoutError): client.fetch("BETA")
            self.assertEqual(read.call_count,4)

    def test_fast_python_skips_curl(self):
        with patch.object(client,"metadata",return_value=(row("v4.2.11"),None)), patch.object(
                client,"curl_metadata") as curl:
            self.assertEqual(client.fetch("STABLE"),self.info)
            curl.assert_not_called()

    def test_hedge_delay_and_curl_win(self):
        gate=client.threading.Event()
        starts=[]
        def slow(*args):
            gate.wait(6)
            return row("v4.2.10"),None
        def fast(url,stop):
            starts.append(client.time.monotonic()-start)
            return row("v4.2.11"),None
        try:
            with patch.object(client,"metadata",side_effect=slow), patch.object(
                    client,"curl_metadata",side_effect=fast):
                start=client.time.monotonic()
                self.assertEqual(client.fetch("STABLE"),self.info)
                self.assertGreaterEqual(starts[0],2)
                self.assertLess(client.time.monotonic()-start,5)
        finally:
            gate.set()

    def test_python_can_win_after_hedge(self):
        gate=client.threading.Event()
        def python(*args):
            gate.wait(3)
            return row("v4.2.11"),None
        def curl(url,stop):
            gate.set()
            stop.wait(3)
            raise ConnectionError()
        with patch.object(client,"HEDGE_SECONDS",.01),patch.object(client,"metadata",side_effect=python),patch.object(
                client,"curl_metadata",side_effect=curl):
            self.assertEqual(client.fetch("STABLE"),self.info)

    def test_invalid_curl_ignored(self):
        gate=client.threading.Event()
        def python(*args):
            gate.wait(3)
            return row("v4.2.11"),None
        def curl(url,stop):
            gate.set()
            return {"tag_name":"v9.9.9","assets":[]},None
        with patch.object(client,"HEDGE_SECONDS",.01),patch.object(client,"metadata",side_effect=python),patch.object(
                client,"curl_metadata",side_effect=curl):
            self.assertEqual(client.fetch("STABLE"),self.info)

    def test_etag(self):
        prior=dict(self.info,etag='"abc"')
        error=client.urllib.error.HTTPError(client.API,304,"unchanged",{},None)
        with patch.object(client,"metadata",side_effect=error) as read:
            self.assertEqual(client.fetch("STABLE",cached=prior),prior)
            read.assert_called_once_with(client.API+"/latest",prior["etag"])

    def test_curl(self):
        release=row("v4.2.11")
        release["assets"][0]["id"]=123
        with patch.object(client,"metadata",side_effect=TimeoutError()), patch.object(
                client,"curl_metadata",return_value=(release,None)):
            self.assertEqual(client.fetch("STABLE"),dict(self.info,asset_id=123))

    def test_asset(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(client,"request",
                side_effect=[TimeoutError(),io.BytesIO(b"zip")]) as read:
            client.download(dict(self.info,asset_id=123),Path(tmp)/"package.zip")
            read.assert_called_with(client.API+"/assets/123")

    def test_curl_redirect(self):
        with patch.object(client,"system_curl",return_value="curl.exe"), patch.object(
                client.subprocess,"CREATE_NO_WINDOW",0,create=True), patch.object(
                client.subprocess,"run") as run:
            run.return_value.returncode=0
            run.return_value.stdout=b"302 https://example.org/wrong.zip"
            with self.assertRaises(ValueError):
                client.curl_zip(self.info["url"],Path("unused"),3)
            self.assertEqual(run.call_count,1)

    def test_resume(self):
        for mode in ("partial","restart","bad range"):
            response=io.BytesIO(b"zip" if mode=="restart" else b"ip")
            if mode!="restart":
                response.status=206
                response.headers={"Content-Range":"bytes 1-2/3" if mode=="partial" else "bytes 0-2/3"}
            with tempfile.TemporaryDirectory() as tmp, patch.object(
                    client,"request",side_effect=[io.BytesIO(b"z"),response]) as read:
                dest=Path(tmp)/"package.zip"
                if mode=="bad range":
                    with self.assertRaises(ValueError): client.download(self.info,dest)
                else:
                    client.download(self.info,dest)
                    self.assertEqual(dest.read_bytes(),b"zip")
                read.assert_called_with(self.info["url"],1)

    def test_selected_release(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(client,"fetch") as api, patch.object(
                client,"request",return_value=io.BytesIO(b"zip")) as read:
            for override in ({},{"url":"https://example.org/a.zip"},{"sha":"0"*64}):
                (Path(tmp)/"selected.json").write_text(client.json.dumps(dict(self.info,**override)))
                client.worker(tmp,"STABLE",self.info["tag"],self.info["sha"])
                result=client.json.loads((Path(tmp)/"result.json").read_text())
                self.assertIn("error" if override else "release",result)
            api.assert_not_called()
            read.assert_called_once_with(self.info["url"])

    def test_integrity(self):
        info=client.choose_release([row("v4.2.9")],"STABLE")
        with tempfile.TemporaryDirectory() as temp:
            for i,data in enumerate((b"zip",b"bad",b"zi",b"zipX")):
                dest=Path(temp)/str(i)
                with patch.object(client,"request",side_effect=lambda *args:io.BytesIO(data)):
                    if i:
                        with self.assertRaises(ValueError): client.download(info,dest)
                    else:
                        client.download(info,dest)
                        self.assertEqual(dest.read_bytes(),data)


if __name__=="__main__":
    unittest.main()
