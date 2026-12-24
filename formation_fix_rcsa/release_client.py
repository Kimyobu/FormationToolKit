"""Isolated network worker. No Blender imports, credentials or scene data."""
import hashlib
import queue
import threading
import os
import subprocess
import tempfile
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


def request(url,offset=0,etag=None):
    check_url(url)
    req = urllib.request.Request(url,headers={"User-Agent":"FormationToolkit-Updater","Accept":"application/vnd.github+json" if url.startswith(API) and "/assets/" not in url else "application/octet-stream"})
    if etag: req.add_header("If-None-Match",etag)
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
    info = dict(tag=tag,url=url,size=asset["size"],sha=digest[7:],notes=(row.get("body") or "")[:5000])
    if type(asset.get("id")) is int and asset["id"]>0:
        info["asset_id"]=asset["id"]
    return info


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
        "id":info.get("asset_id"),"state":"uploaded","name":filename,"size":info["size"],
        "browser_download_url":info["url"],"digest":"sha256:"+info["sha"]}]}
    validated=choose_release([row],channel)
    tag_header=info.get("etag")
    if isinstance(tag_header,str) and re.fullmatch(r'(?:W/)?"[a-zA-Z0-9._:-]{1,160}"',tag_header):
        validated["etag"]=tag_header
    return validated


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


def explain(exc):
    if isinstance(exc,urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    reason=getattr(exc,"reason",exc)
    if isinstance(reason,ssl.SSLError): return "TLS verification failed"
    if isinstance(reason,TimeoutError): return "timeout"
    return type(reason).__name__


def metadata(url,etag=None):
    with request(url,etag=etag) as res:
        raw=res.read(4*1024**2+1)
        header=res.headers.get("ETag")
    if len(raw)>4*1024**2: raise ValueError("Release response too large")
    return json.loads(raw),header


HEDGE_SECONDS=2.0

def curl_metadata(url,stop):
    # Fixed Windows binary and API endpoint only. Never follow unchecked redirects.
    exe=system_curl()
    if not exe: raise ConnectionError("curl unavailable")
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/"response.json"
        result=subprocess.Popen([str(exe),"-q","-s","--connect-timeout","5","--max-time","12",
            "--max-filesize","4194304","-H","Accept: application/vnd.github+json",
            "-A","FormationToolkit-Updater","-o",str(dest),"-w","%{http_code}",url],
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        with result:
            while result.poll() is None:
                if stop.wait(.025):
                    result.kill()
                    result.wait()
                    raise ConnectionError("Superseded")
            status=result.stdout.read()
        if result.returncode in (60,77): raise ValueError("curl TLS verification failed")
        if result.returncode or status!=b"200": raise ConnectionError("curl failed")
        if dest.stat().st_size>4194304: raise ValueError("Release response too large")
        return json.loads(dest.read_bytes()),None


def fetch(channel,progress=lambda message:None,cached=None):
    stable=channel=="STABLE"
    url=API+("/latest" if stable else "?per_page=100")
    prior=validate_release(cached,channel) if cached else {}
    def attempt(index):
        progress(f"GitHub API ({index+1}/4)")
        results=queue.Queue()
        stop=threading.Event()

        def probe(source):
            try:
                rows,etag=(metadata(url,prior.get("etag")) if source=="Python"
                           else curl_metadata(url,stop))
                result=choose_release([rows] if stable else rows,channel)
                if etag: result["etag"]=etag
                results.put((source,validate_release(result,channel),None))
            except Exception as exc:
                if (source=="Python" and isinstance(exc,urllib.error.HTTPError)
                        and exc.code==304 and prior.get("etag")):
                    results.put(("HTTP 304",prior,None))
                else:
                    results.put((source,None,exc))

        # The isolated worker exits without waiting for a slow urllib socket.
        threading.Thread(target=probe,args=("Python",),daemon=True).start()
        curl=None
        errors=[]
        try:
            try:
                first=results.get(timeout=HEDGE_SECONDS)
            except queue.Empty:
                first=None
            if first:
                source,value,error=first
                if value:
                    progress(source+" verified")
                    return value
                if not transient(error): raise error
                errors.append(error)
                progress("API: "+explain(error))
            if not errors or not isinstance(errors[0],urllib.error.HTTPError):
                progress("Starting curl after 2s" if not first else "Trying Windows curl")
                curl=threading.Thread(target=probe,args=("curl",))
                curl.start()
                while len(errors)<2:
                    source,value,error=results.get()
                    if value:
                        progress(source+" verified")
                        return value
                    progress(source+": "+explain(error))
                    errors.append(error)
        finally:
            stop.set()
            if curl: curl.join()
        for error in errors:
            if not transient(error): raise error
        if not stable: raise errors[0]
        progress("Checking GitHub JSON backup")
        try:
            manifest,_=metadata(MANIFEST)
            return validate_release(manifest,channel)
        except urllib.error.HTTPError as fallback:
            if fallback.code!=404: raise
            raise errors[0]
    return retry(attempt,progress)


def system_curl():
    exe=Path(os.environ.get("SystemRoot","C:/Windows"))/"System32"/"curl.exe"
    return exe if os.name=="nt" and exe.is_file() else None


def curl_zip(url,path,size):
    # Check every redirect before opening it. No user curl config or credentials.
    for _ in range(5):
        check_url(url)
        result=subprocess.run([str(system_curl()),"-q","-g","-s","--connect-timeout","6",
            "--max-time","90","--max-filesize",str(size),"-H","Accept: application/octet-stream",
            "-A","FormationToolkit-Updater","-o",str(path),"-w","%{http_code} %{redirect_url}",url],
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode in (60,77): raise ValueError("curl TLS verification failed")
        if result.returncode: raise ConnectionError("curl transfer interrupted")
        code,_,location=result.stdout.decode().partition(" ")
        if code=="200":
            if path.stat().st_size!=size: raise ConnectionError("Incomplete curl transfer")
            return
        if code not in ("301","302","303","307","308"):
            raise ConnectionError("curl HTTP "+code)
        url=location
    raise ValueError("Too many redirects")


def download(info,path,progress=lambda message:None):
    def attempt(index):
        offset=path.stat().st_size if path.exists() else 0
        use_api=index%2 and info.get("asset_id")
        url=API+"/assets/"+str(info["asset_id"]) if use_api else info["url"]
        progress(("Asset API" if use_api else "Release ZIP")+f" ({index+1}/4)")
        if index>=2 and not offset and system_curl():
            progress("Trying Windows curl ZIP")
            return curl_zip(url,path,info["size"])
        with (request(url,offset) if offset else request(url)) as res:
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
    trace=[]
    def progress(message):
        trace.append(message)
        (folder/"progress.txt").write_text(message,encoding="utf8")
    try:
        if tag:
            info=validate_release(json.loads((folder/"selected.json").read_text(encoding="utf8")),channel)
            if (tag,expected)!=(info["tag"],info["sha"]):
                raise ValueError("Release changed. Check again.")
            download(info,folder/"package.zip",progress)
        else:
            cache=folder/"prior.json"
            info=fetch(channel,progress,json.loads(cache.read_text()) if cache.exists() else None)
        result={"release":info}
    except urllib.error.HTTPError as exc:
        result={"error":f"GitHub HTTP {exc.code}. Try later or use Update from ZIP."}
    except Exception as exc:
        result={"error":str(exc)[:200] if isinstance(exc,ValueError) else
                "GitHub: "+explain(exc)+". Retry or use Update from ZIP."}
    result["trace"]=trace[-8:]
    (folder/"result.json").write_text(json.dumps(result),encoding="utf8")


if __name__=="__main__":
    worker(*sys.argv[1:])
    sys.exit(0)
