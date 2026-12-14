"""Standalone NumPy worker. Only numeric arrays cross the process boundary."""
from pathlib import Path
import sys
import math
import time
import numpy as np
from boundary import FlightBox
from spatial import candidates, nearest
import timeline


def flexible(A,B,box,gap,start,end,fps,limit,progress):
    A,B=box.fit_pose(A,gap),box.fit_pose(B,gap)
    if A is None or B is None: return "Endpoint too large. Change layout first."

    norm=lambda x:np.linalg.norm(x,axis=-1)
    dot=lambda x,y:np.einsum('ij,ij->i',x,y)
    if min(nearest(A),nearest(B))<gap:
        return "Endpoint spacing is below RCSA minimum"
    reverse = np.ptp(A,axis=0).max()>np.ptp(B,axis=0).max()
    # เผื่อระยะก่อนเปลี่ยนรูป คงตำแหน่งจริงที่คีย์ซ้ายและขวา
    X,Y=(B,A) if reverse else (A,B)
    P=np.linspace(X+(X-X.mean(0))*0.12,Y+(Y-Y.mean(0))*0.12,9)
    for h in range(1,len(P)-1):
        P[h]+=(P[h]-P[h].mean(axis=0))*0.22*np.sin(np.pi*h/(len(P)-1))
    # หาเวลาที่แต่ละคู่ใกล้ที่สุดในช่วงเส้นตรง ปรับเฉพาะจุดพัก
    P=np.array([box.constrain(row) for row in P])
    rng=np.random.default_rng(19)
    for repeat in range(180):
        progress(repeat+1,180)
        minimum=1e10
        for h in range(len(P)-1):
            for i,j in candidates(P[h],P[h+1],gap+.05):
                u=P[h,i]-P[h,j]
                v=P[h+1,i]-P[h+1,j]-u
                t=np.clip(-dot(u,v)/np.maximum(dot(v,v),1e-15),0,1)
                vec=u+t[:,None]*v
                d=norm(vec)
                minimum=min(minimum,d.min())
                weight=(1-t)*(h>0)+t*(h+1<len(P)-1)
                target=gap+0.05*weight
                ids=np.where(d<target)[0]
                if not len(ids): continue
                a=(1-t[ids])*(h>0)
                b=t[ids]*(h+1<len(P)-1)
                direction=vec[ids]/np.maximum(d[ids,None],1e-10)
                zero=d[ids]<1e-10
                if zero.any():
                    perp=np.cross(v[ids[zero]],rng.normal(size=(zero.sum(),3)))
                    direction[zero]=perp/np.maximum(norm(perp)[:,None],1e-10)
                push=direction*((target[ids]-d[ids])*0.55/np.maximum(a*a+b*b,1e-10))[:,None]
                for r,w in [(h,a),(h+1,b)]:
                    np.add.at(P[r],i[ids],push*w[:,None])
                    np.add.at(P[r],j[ids],-push*w[:,None])
        outside=box.outside(P)
        if outside:
            P=box.world(np.clip(box.local(P),box.lo,box.hi))
        elif minimum>=gap+1e-6: break
    # ตรวจค่าที่ Blender จะเก็บจริง รวมจุดใกล้สุดระหว่างเฟรม
    if reverse: P=P[::-1]
    P=np.concatenate((A[None],P,B[None]))
    P=P.astype(np.float32).astype(float)
    if box.outside(P): return "Outside area. Keys unchanged."
    minimum=math.inf
    for left,right in zip(P,P[1:]):
        for i,j in candidates(left,right,gap):
            u=left[i]-left[j]
            v=right[i]-right[j]-u
            t=np.clip(-dot(u,v)/np.maximum(dot(v,v),1e-15),0,1)
            minimum=min(minimum,float(norm(u+t[:,None]*v).min()))
    if not np.isfinite(P).all() or minimum<gap-1e-8:
        return f"No solution for {start}-{end}. Keys unchanged."
    spans=np.maximum(1,np.ceil(norm(np.diff(P,axis=0)).max(axis=1)*fps/(limit*0.96))).astype(int)
    slack=max(0,end-start-int(spans.sum()))
    spans+=slack//len(spans)
    spans[:slack%len(spans)]+=1
    frames=[start]+(start+spans.cumsum()).tolist()
    delta=frames[-1]-end
    return frames,P


def solve(folder):
    last = 0
    def progress(index,total):
        nonlocal last
        if time.monotonic()-last > .12:
            (folder/"progress").write_text(f"{index} {total}")
            last = time.monotonic()

    with np.load(folder/"input.npz",allow_pickle=False) as payload:
        box = FlightBox.__new__(FlightBox)
        for name in ("origin","mat","inv","lo","hi"):
            setattr(box,name,payload[name])
        A,B = payload["A"],payload["B"]
        start,end,locked = map(int,payload["timing"])
        fps,limit,gap = payload["limits"]
        mode,axis,depth,optimize=payload["options"]
        if optimize:
            cache=folder/"order.npy"
            if not cache.exists():
                np.save(cache,timeline.match(A,B,payload["colors"],limit/fps))
            B=B[np.load(cache)]
        required=math.ceil(timeline.norm(B-A).max()*fps/limit)
        if required>end-start:
            (folder/"retry").write_text(str(required))
            return
        if locked:
            path = folder/"samples.raw"
            samples = np.memmap(path,dtype=float,mode="r",shape=(4*(end-start)+1,int(payload["moving"]),3)) if path.exists() else None
            result = timeline.plan(payload["static"],samples,start,end-start,A,B,box,gap,limit/fps,progress,("AUTO","DEPTH","PLANE","ORIGINAL")[int(mode)],int(axis),depth)
            if result is None:
                (folder/"retry").touch()
                return
            frames,P,minimum,ratio = result
        else:
            result = flexible(A,B,box,gap,start,end,fps,limit,progress)
            if isinstance(result,str):
                raise ValueError(result)
            frames,P = result
            minimum = float("inf")
            for a,b in zip(P,P[1:]):
                for i,j in candidates(a,b,gap):
                    d = timeline.closest(a[i]-a[j],b[i]-b[j])[0]
                    minimum = min(minimum,float(d.min()))
        speed = float((timeline.norm(np.diff(P,axis=0))/np.diff(frames)[:,None]).max()*fps)
        if not np.isfinite(P).all() or box.outside(P) or speed>limit or minimum<gap:
            raise ValueError("Final validation failed. Keys unchanged.")
        np.savez(folder/"result.npz",frames=frames,P=P,minimum=minimum,speed=speed)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
