"""Local R5 steering experiment. No access to simulator pose, scene or terrain."""
import math
from statistics import median
from collections import Counter

def landmarks(points):
    # Use isolated, narrow background reflectors, not the nearby tracked person.
    groups=[]
    for a,r in sorted(points):
        if not 2.4<r<11.5:continue
        if not groups or a-groups[-1][-1][0]>.02 or abs(groups[-1][-1][1]-r)>.15:
            groups.append([])
        groups[-1].append((a,r))
    return [((g[0][0]+g[-1][0])*.5,median(x[1] for x in g))
            for g in groups if len(g)<=4 and (g[-1][0]-g[0][0])*g[0][1]<.095]

def scan_yaw(prev,cur,dx,dt):
    if not .06<=dt<=.15:return None
    deltas=[]
    for a,r in prev:
        x=r*math.cos(a)-dx
        y=r*math.sin(a)
        predicted=math.atan2(y,x)
        dist=math.hypot(x,y)
        candidates=[predicted-b for b,s in cur if abs(s-dist)<.15 and abs(predicted-b)<.23]
        if len(candidates)==1:deltas.append(candidates[0])
    if len(deltas)<4:return None
    center=median(deltas)
    agree=[v for v in deltas if abs(v-center)<.023]
    if len(agree)<max(4,.6*len(deltas)):return None
    return median(agree)/dt

SLOW=.32
BOOST=1.
def correction(bearing,rate,yaw,velocity,turn,limit):
    # Rising absolute bearing indicates departure. Require consistent yaw sign
    # to use background motion as additional feedback, never as a target.
    direction=math.copysign(1.,bearing)
    away=max(0.,direction*rate)
    adverse=max(0.,-direction*yaw) if yaw is not None else 0.
    error=abs(bearing)
    demand=max(0.,min(1.,(error-.09)/.28))
    slip=min(1.,max(0.,(away+.65*adverse-.38)/.65))*min(1.,error/.12)
    boost=max(demand,slip)
    if boost==0 or velocity<0:return velocity,turn
    turn+=direction*boost*BOOST*(.65*error+.45*away+.42*adverse)
    turn=max(-limit,min(limit,turn))
    cap=.85-SLOW*boost
    return min(velocity,cap),turn

class Steering:
    def __init__(self,bus):
        self.node=bus.controller
        self.original=self.node.obstacle_command
        self.node.obstacle_command=self.adjust
        self.sync=bus.sync
        self.previous=[]
        self.time=None
        self.stats=Counter()
        self.log=[]

    def adjust(self,linear_x,angular_z,target_xy,target_bearing,at_edge=False):
        n=self.node
        now=self.sync.now_sec()
        dt=now-self.time if self.time is not None else 0.
        points=landmarks(self.sync.scan_points)
        yaw=scan_yaw(self.previous,points,n.v_wheels*dt,dt)
        self.previous,self.time=points,now
        self.stats['calls']+=1
        self.stats['matched']+=int(yaw is not None)
        v,w=correction(target_bearing,n.bearing_rate,yaw,linear_x,angular_z,min(n.angular_limit,n.bearing_limit))
        self.stats['slower']+=int(v<linear_x)
        self.stats['turn']+=int(w!=angular_z)
        self.log.append([round(now,3),yaw,linear_x,angular_z,v,w])
        # Preserve the existing obstacle checks and speed limits as the final step.
        return self.original(v,w,target_xy,target_bearing,at_edge=at_edge)

