"""Run with Blender's bundled Python."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'formation_fix_rcsa'))
from timeline import plan, match, repair, nearest
from boundary import FlightBox

a=np.array([[-5.,0.,0.],[5.,0.,0.]])
assert list(match(a,a[::-1],np.zeros(2),.18))==[1,0]
assert list(match(a,a[::-1],np.arange(2),.18))==[0,1]
assert nearest(repair(a*.1999995,2))>=2
try:
    repair(a*.195,2)
except ValueError:
    pass
else:
    raise AssertionError("Excessive repair")
box=FlightBox.__new__(FlightBox)
box.mat=box.inv=np.eye(3)
box.origin=np.zeros(3)
box.hi=np.full(3,20.)
box.lo=-box.hi
for mode in ('AUTO','PLANE','DEPTH','ORIGINAL'):
    frames,p,d,speed=plan(np.empty((0,3)),None,0,100,a,a[::-1],box,2,.18,mode=mode)
    assert d>=2 and speed<=1
    if mode=='PLANE': assert not p[:,:,1].any()
    if mode=='AUTO': assert 0<abs(p[:,:,1]).max()<=4
print("PASS smart assignment, precision and avoidance")
