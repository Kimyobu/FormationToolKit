"""Compare the current client against 4.2.12. Run from repo root. --live uses GitHub."""
import hashlib
import io
import sys
import time
import tempfile
import subprocess
import types
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path.cwd()/"formation_fix_rcsa"))
import release_client as new
old=types.ModuleType("v4212")
exec(subprocess.check_output(["git","show","674387f:formation_fix_rcsa/release_client.py"]),old.__dict__)

def scenario(client,case):
    data=b"zip"
    name="FormationToolkit_4.2.12_Windows_x64.zip"
    asset=dict(id=123,state="uploaded",name=name,size=len(data),
               browser_download_url=f"https://github.com/{client.REPO}/releases/download/v4.2.12/{name}",
               digest="sha256:"+hashlib.sha256(data).hexdigest())
    row=dict(tag_name="v4.2.12",assets=[asset])
    info=client.choose_release([row],"STABLE")
    def read(url,*args,**kwargs):
        if case=="urllib down" or case=="api down" and url.startswith(client.API):
            raise TimeoutError()
        value=info if url==client.MANIFEST else [row] if "?" in url else row
        return value if client==old else (value,None)
    def request(url,*args):
        if case=="urllib down": raise TimeoutError()
        if case=="github.com down" and url.startswith("https://github.com/"): raise TimeoutError()
        return io.BytesIO(b"bad" if case=="bad digest" else data)
    with tempfile.TemporaryDirectory() as tmp, patch.object(client,"request",request), patch.object(
            client,"metadata",read), patch.object(new,"curl_metadata",return_value=(row,None)),patch.object(
            new,"system_curl",return_value=True),patch.object(new,"curl_zip",
            side_effect=lambda url,path,size:path.write_bytes(data)),patch.object(time,"sleep"):
        try:
            client.download(client.fetch("STABLE"),Path(tmp)/"package.zip")
            return "downloaded"
        except (TimeoutError,ValueError):
            return "blocked"

if __name__=="__main__":
    for case in ("normal","api down","urllib down","github.com down","bad digest"):
        print(case,*[scenario(c,case) for c in (old,new)])
    if "--live" in sys.argv:
        prior=None
        for i in range(6):
            for c in ([old,new] if i%2==0 else [new,old]):
                t=time.monotonic()
                log=[]
                try:
                    if c==old:
                        r=c.fetch("STABLE",log.append)
                    else:
                        r=c.fetch("STABLE",log.append,prior)
                        prior=r
                    result=r["tag"]
                except Exception as exc:
                    result=type(exc).__name__
                print(i+1,c.__name__,round(time.monotonic()-t,2),result,log,flush=True)
