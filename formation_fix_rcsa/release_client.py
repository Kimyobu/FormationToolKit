"""Isolated network worker. No Blender imports, credentials or scene data."""
import hashlib
import http.client
import time
import ssl
import random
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


def request(url,offset=0):
    check_url(url)
    req = urllib.request.Request(url,headers={"User-Agent":"FormationToolkit-Updater","Accept":"application/vnd.github+json" if url.startswith(API) else "application/octet-stream"})
    if offset: req.add_header("Range",f"bytes={offset}-")
    return urllib.request.build_opener(GitHubRedirect()).open(req,timeout=10 if url.startswith(API) else 18)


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


MANIFEST = f"https://github.com/{REPO}/releases/latest/download/FormationToolkit-update.json"


def validate_release(info,channel):
    if not isinstance(info,dict) or type(info.get("size")) is not int or not all(
            isinstance(info.get(k),str) for k in ("tag","url","sha")):
        raise ValueError("Invalid release information")
    tag = info["tag"]
    key = version_key(tag)
    if channel=="STABLE" and key[3]!=3:
        raise ValueError("Pre-release on stable channel")
    filename = info["url"].rsplit("/",1)[-1]
    row = {"tag_name":tag,"body":info.get("notes",""),"assets":[{
        "state":"uploaded","name":filename,"size":info["size"],
        "browser_download_url":info["url"],"digest":"sha256:"+info["sha"]}]}
    return choose_release([row],channel)


def transient(exc):
    if isinstance(exc,urllib.error.HTTPError):
        return exc.code in (408,429,500,502,503,504) or (
            exc.code==403 and exc.headers.get("X-RateLimit-Remaining")=="0")
    if isinstance(exc,urllib.error.URLError):
        return not isinstance(exc.reason,ssl.SSLError)
    return isinstance(exc,(TimeoutError,ConnectionError,http.client.IncompleteRead))


def retry(operation,progress):
    for attempt in range(4):
        try:
            return operation(attempt)
        except Exception as exc:
            if not transient(exc) or attempt==3: raise
            if isinstance(exc,urllib.error.HTTPError):
                delay = int(exc.headers.get("Retry-After","0") or 0)
                if delay>15 or exc.code==403: raise
            else:
                delay=0
            progress(f"Network interrupted. Retry {attempt+2}/4")
            time.sleep(max(delay,2**attempt)+random.random())


def metadata(url):
    with request(url) as res:
        raw=res.read(4*1024**2+1)
    if len(raw)>4*1024**2: raise ValueError("Release response too large")
    return json.loads(raw)


def fetch(channel,progress=lambda message:None):
    def attempt(index):
        progress(f"Checking GitHub ({index+1}/4)")
        try:
            return choose_release(metadata(API+"?per_page=100"),channel)
        except Exception as exc:
            if channel!="STABLE" or not transient(exc): raise
            progress("Checking backup release information")
            try:
                return validate_release(metadata(MANIFEST),channel)
            except urllib.error.HTTPError as fallback:
                if fallback.code!=404: raise
                raise exc
    return retry(attempt,progress)


def download(info,path,progress=lambda message:None):
    def attempt(index):
        offset=path.stat().st_size if path.exists() else 0
        progress(f"Downloading Toolkit ({index+1}/4)")
        with (request(info["url"],offset) if offset else request(info["url"])) as res:
            partial=getattr(res,"status",200)==206
            if partial:
                expected=f"bytes {offset}-{info['size']-1}/{info['size']}"
                if res.headers.get("Content-Range")!=expected:
                    raise ValueError("Invalid partial download")
            with path.open("ab" if partial else "wb") as out:
                while True:
                    block=res.read(256*1024)
                    if not block: break
                    if out.tell()+len(block)>info["size"]: raise ValueError("Unexpected package size")
                    out.write(block)
                if out.tell()!=info["size"]: raise ConnectionError("Incomplete download")
    try:
        retry(attempt,progress)
    except ConnectionError as exc:
        raise ValueError("Download interrupted. Try Download & Install again.") from exc
    with path.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest()!=info["sha"]:
            raise ValueError("SHA-256 mismatch. Installation stopped.")


def worker(directory,channel,tag="",expected=""):
    folder=Path(directory)
    def progress(message):
        (folder/"progress.txt").write_text(message,encoding="utf8")
    try:
        if tag:
            info=validate_release(json.loads((folder/"selected.json").read_text(encoding="utf8")),channel)
            if (tag,expected)!=(info["tag"],info["sha"]):
                raise ValueError("Release changed. Check again.")
            download(info,folder/"package.zip",progress)
        else:
            info=fetch(channel,progress)
        result={"release":info}
    except urllib.error.HTTPError as exc:
        result={"error":f"GitHub HTTP {exc.code}. Try later or use Update from ZIP."}
    except Exception as exc:
        result={"error":str(exc)[:200] if isinstance(exc,ValueError) else
                "GitHub connection failed. Retry or use Update from ZIP."}
    (folder/"result.json").write_text(json.dumps(result),encoding="utf8")


if __name__=="__main__":
    worker(*sys.argv[1:])
    sys.exit(0)
