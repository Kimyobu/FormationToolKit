import sys,time
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/"tests"))
from bench_updater import old,new,patch
import json
release=json.loads(Path("FormationToolkit-update.json").read_text())
def delayed(url,*args):
    if url==old.MANIFEST:
        time.sleep(.25)
        return release
    time.sleep(10)
    raise TimeoutError()
def standby(*args):
    time.sleep(.25)
    return dict(tag_name=release["tag"],assets=[dict(name=release["url"].split("/")[-1],state="uploaded",browser_download_url=release["url"],digest="sha256:"+release["sha"],size=release["size"])]),None
for client in (old,new):
    with patch.object(client,"metadata",side_effect=delayed),patch.object(new,"curl_metadata",side_effect=standby):
        start=time.monotonic()
        assert client.fetch("STABLE")["sha"]==release["sha"]
        print(client.__name__,round(time.monotonic()-start,3))
