"""Isolated network worker. No Blender imports, credentials or scene data."""
import hashlib
import json
from pathlib import Path
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

REPO = "Kimyobu/FormationToolKit"
API = "https://api.github.com/repos/" + REPO + "/releases"
LIMIT = 160 * 1024**2
HOSTS = {"github.com", "api.github.com", "release-assets.githubusercontent.com",
         "objects.githubusercontent.com", "github-releases.githubusercontent.com"}


def version_key(tag):
    match = re.fullmatch(r"v?(\d{1,6})\.(\d{1,6})\.(\d{1,6})(?:[-.]?(alpha|beta|rc)[.-]?(\d{1,6}))?",tag,re.I)
    if not match:
        raise ValueError("Invalid release version")
    major,minor,patch,stage,index = match.groups()
    return (int(major),int(minor),int(patch),{"alpha":0,"beta":1,"rc":2,"":3}[(stage or "").lower()],int(index or 0))


def check_url(url):
    u = urllib.parse.urlsplit(url)
    if u.scheme!="https" or u.hostname not in HOSTS or u.port not in (None,443) or u.username is not None:
        raise ValueError("Unexpected download host")


class GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def request(url):
    check_url(url)
    req = urllib.request.Request(url,headers={"User-Agent":"FormationToolkit-Updater","Accept":"application/vnd.github+json" if url.startswith(API) else "application/octet-stream"})
    return urllib.request.build_opener(GitHubRedirect()).open(req,timeout=25)


def choose_release(rows,channel):
    candidates = []
    for row in rows:
        if row.get("draft"): continue
        tag = row.get("tag_name","")
        try:
            key = version_key(tag)
        except ValueError:
            continue
        if channel=="STABLE" and (row.get("prerelease") or key[3]!=3): continue
        candidates.append((key,row))
    if not candidates:
        raise ValueError("No releases for this channel")
    key,row = max(candidates,key=lambda item:item[0])
    tag = row["tag_name"]
    prefix = "FormationToolkit_" + ".".join(map(str,key[:3]))
    files = [a for a in row.get("assets",[]) if a.get("state")=="uploaded" and
             re.fullmatch(re.escape(prefix)+r"(?:[_-](?:alpha|beta|rc)\d+)?_Windows_x64\.zip",a["name"],re.I)]
    if len(files)!=1:
        raise ValueError("Missing or ambiguous Windows x64 package")
    asset = files[0]
    url = f"https://github.com/{REPO}/releases/download/{tag}/{asset['name']}"
    digest = asset.get("digest") or ""
    if asset.get("browser_download_url")!=url or not re.fullmatch("sha256:[0-9a-f]{64}",digest):
        raise ValueError("Missing GitHub digest or unexpected asset URL")
    if not 0<asset["size"]<=LIMIT:
        raise ValueError("Unsupported download size")
    return dict(tag=tag,url=url,size=asset["size"],sha=digest[7:],notes=(row.get("body") or "")[:5000])


def fetch(channel):
    with request(API+"?per_page=100") as res:
        raw = res.read(4*1024**2+1)
    if len(raw)>4*1024**2: raise ValueError("Release response too large")
    return choose_release(json.loads(raw),channel)


def download(info,path):
    digest = hashlib.sha256()
    with request(info["url"]) as res, path.open("xb") as out:
        while True:
            block = res.read(256*1024)
            if not block: break
            if out.tell()+len(block)>info["size"]: raise ValueError("Unexpected package size")
            digest.update(block)
            out.write(block)
        if out.tell()!=info["size"] or digest.hexdigest()!=info["sha"]:
            raise ValueError("Incomplete download or SHA-256 mismatch")


def worker(directory,channel,tag="",expected=""):
    folder = Path(directory)
    try:
        info = fetch(channel)
        if tag:
            if (tag,expected)!=(info["tag"],info["sha"]):
                raise ValueError("Release changed. Check again.")
            download(info,folder/"package.zip")
        result = {"release":info}
    except urllib.error.HTTPError as exc:
        result = {"error":f"GitHub HTTP {exc.code}. Try later."}
    except Exception as exc:
        result = {"error":str(exc)[:200] if isinstance(exc,ValueError) else "GitHub unavailable. Check your connection."}
    (folder/"result.json").write_text(json.dumps(result),encoding="utf8")


if __name__=="__main__":
    worker(*sys.argv[1:])
    sys.exit(0)
