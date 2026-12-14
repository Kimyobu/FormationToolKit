import numpy as np
if __package__:
    from .spatial import candidates, nearest
else:
    from spatial import candidates, nearest


class FlightBox:
    def __init__(self,s):
        import bpy
        obj=s.rcsa_safety_boundary_object or bpy.data.objects.get("Area_Flight")
        self.error=""
        self.mat=np.eye(3)
        self.origin=np.zeros(3)
        if obj:
            if obj.animation_data or obj.parent or obj.constraints or obj.modifiers or getattr(obj.data,'shape_keys',None):
                self.error="Use a static flight boundary"
                return
            m=np.array(obj.matrix_world)
            self.mat=m[:3,:3].T
            self.origin=m[:3,3]
            c=np.array(obj.bound_box)
            lo,hi=c.min(0),c.max(0)
        else:
            x,y=s.rcsa_safety_area_x,s.rcsa_safety_area_y
            lo=np.array([-x,-y,s.rcsa_safety_alt_min])
            hi=np.array([x,y,2*s.rcsa_safety_alt_max])
        self.inv=np.linalg.inv(self.mat)
        margin=(s.formation_kit.margin+0.00005)*np.linalg.norm(self.inv,axis=0)
        self.lo,self.hi=lo+margin,hi-margin
        if np.any(self.hi<=self.lo): self.error="Check flight area dimensions or margin"

    def local(self,p):
        return (np.asarray(p)-self.origin)@self.inv

    def world(self,q):
        return q@self.mat+self.origin

    def outside(self,p):
        q=self.local(p)
        return int(np.any((q<self.lo-0.00002)|(q>self.hi+0.00002),axis=-1).sum())

    def constrain(self,p):
        q=self.local(p)
        low=self.lo-q.min(0)
        high=self.hi-q.max(0)
        shift=np.where(low<=high,np.clip(0,low,high),(low+high)/2)
        return self.world(np.clip(q+shift,self.lo,self.hi))

    def fit_pose(self,p,gap):
        p=np.asarray(p,dtype=float)
        if not self.outside(p): return p
        q=self.local(p)
        factor=min(1.,float(((self.hi-self.lo)/np.maximum(np.ptp(q,axis=0),1e-10)).min()))
        if factor<0.88 or (factor<1 and gap<=0): return None
        a=self.constrain((p-p.mean(0))*factor+p.mean(0))
        if factor>=1 or len(a)<2: return a

        rng=np.random.default_rng(12)
        a+=rng.normal(size=a.shape)*np.minimum(np.ptp(a,axis=0),1)*gap*.008
        a=self.world(np.clip(self.local(a),self.lo,self.hi))
        for step in range(450):
            shifts=np.zeros_like(a)
            for u,v in candidates(a,a,gap+.003):
                d=a[u]-a[v]
                length=np.linalg.norm(d,axis=1)
                near=length<gap+0.002
                if not near.any(): continue
                push=d[near]*(((gap+.003)/np.maximum(length[near],1e-12)-1)*.48)[:,None]
                np.add.at(shifts,u[near],push)
                np.add.at(shifts,v[near],-push)
            if not shifts.any(): break
            a+=shifts
            a=self.world(np.clip(self.local(a),self.lo,self.hi))
        a=a.astype(np.float32).astype(float)
        if self.outside(a) or nearest(a)<gap: return None
        return a
