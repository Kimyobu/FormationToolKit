"""Plan position keys with immutable endpoints and read-only neighboring drones."""
import math
import numpy as np


def curves(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return []
    action = ad.action
    if getattr(action, 'is_action_layered', hasattr(action,'layers')) and hasattr(ad,'action_slot_handle'):
        return [f for layer in action.layers for strip in layer.strips
                for bag in getattr(strip,'channelbags',())
                if bag.slot_handle == ad.action_slot_handle for f in bag.fcurves]
    return list(action.fcurves)


def norm(v):
    return np.linalg.norm(v, axis=-1)


def closest(u, end):
    v = end-u
    dot = lambda x,y: np.einsum('ij,ij->i',x,y)
    t = np.clip(-dot(u,v)/np.maximum(dot(v,v),1e-20),0,1)
    vec = u+t[:,None]*v
    return norm(vec), vec, t, v


if __package__:
    from .spatial import candidates
else:
    from spatial import candidates


def plan(static, samples, start, duration, A, B, box, gap, step, progress=None):
    # The movable path is linear between integer keys. For each segment,
    # project relative motion onto its closest point, including both endpoints.
    frames = start+np.rint(np.linspace(0,duration,min(12,duration)+1)).astype(int)
    P = A+(B-A)*((frames-start)/duration)[:,None,None]
    allowed = np.diff(frames)*step
    rng = np.random.default_rng(42)

    def contacts(h):
        a,b = P[h],P[h+1]
        for i,j in candidates(a,b,gap+.025):
            yield i,j,closest(a[i]-a[j],b[i]-b[j])
        if len(static):
            radius = max(gap+.025, float(norm(static-a[0]).min()))
            for si,sj in candidates(a,b,radius,(static,static)):
                yield si,None,closest(a[si]-static[sj],b[si]-static[sj])
        if samples is not None:
            lo,hi = 4*(frames[h:h+2]-start)
            obs = samples[lo:hi+1]
            bounds = obstacle_bounds[h]
            radius = max(gap+.1, float(norm(obs[0]-a[0]).min()))
            for left,right in candidates(a,b,radius,bounds):
                for k in range(0,len(left),max(1,60000//(hi-lo))):
                    l=left[k:k+max(1,60000//(hi-lo))]
                    r=right[k:k+len(l)]
                    rel=np.linspace(a[l],b[l],hi-lo+1)-obs[:,r]
                    d,v,t,w=closest(rel[:-1].reshape(-1,3),rel[1:].reshape(-1,3))
                    idx=d.reshape(-1,len(l)).argmin(0)
                    ids=idx*len(l)+np.arange(len(l))
                    yield l,None,(d[ids],v[ids],(idx+t[ids])/(hi-lo),w[ids])

    obstacle_bounds = []
    if samples is not None:
        for begin,end in zip(frames,frames[1:]):
            segment = samples[4*(begin-start):4*(end-start)+1]
            obstacle_bounds.append((segment.min(0),segment.max(0)))
    for iteration in range(200):
        if progress:
            progress(iteration+1,200)
        P = P.astype(np.float32).astype(float)
        minimum = math.inf
        shifts = np.zeros_like(P)
        speed_ratio = float((norm(np.diff(P,axis=0))/allowed[:,None]).max())
        if not np.isfinite(P).all():
            return None
        for h in range(len(P)-1):
            for left,right,(d,v,t,w) in contacts(h):
                minimum=min(minimum,float(d.min()))
                ids=np.flatnonzero(d<gap+.025)
                if not len(ids):
                    continue
                u=t[ids]
                f=(1-u)*(h>0)
                g=u*(h+1<len(P)-1)
                direction=v[ids]/np.maximum(d[ids,None],1e-10)
                zero=d[ids]<1e-7
                if zero.any():
                    axis=w[ids[zero]]
                    perp=np.cross(axis,rng.normal(size=axis.shape))
                    perp[norm(perp)<1e-10]=[0,1,0]
                    direction[zero]=perp/norm(perp)[:,None]
                scale=(gap+.025-d[ids])/np.maximum(f*f+g*g,.02)
                push=direction*scale[:,None]*(.42 if right is not None else .84)
                for row,weight in [(h,f),(h+1,g)]:
                    np.add.at(shifts[row],left[ids],push*weight[:,None])
                    if right is not None:
                        np.add.at(shifts[row],right[ids],-push*weight[:,None])
        if minimum>=gap and speed_ratio<=1.0 and not box.outside(P):
            return frames.tolist(),P,minimum,speed_ratio
        if duration==1:
            break
        P[1:-1]+=shifts[1:-1]
        # Spread detours over adjacent keys to avoid a single fast segment.
        P[1:-1]+=.12*((P[2:]+P[:-2])*.5-P[1:-1])/(1+iteration*.3)
        for _ in range(4):
            for h,limit in enumerate(allowed):
                delta=P[h+1]-P[h]
                excess=np.maximum(0,1-limit*.9995/np.maximum(norm(delta),1e-12))
                move=delta*excess[:,None]/(1+(0<h<len(P)-2))
                if h: P[h]+=move
                if h+1<len(P)-1: P[h+1]-=move
        P[1:-1]=box.world(np.clip(box.local(P[1:-1]),box.lo,box.hi))
    return None
