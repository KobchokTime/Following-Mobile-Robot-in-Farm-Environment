from pathlib import Path
import sys, math, os
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'deps'))
import mujoco as mj
import numpy as np

# One elevation raster drives contact, the visible mesh and the scanner.
Y,X=np.mgrid[-5:21:521j,-3:27:601j]
H=(.26*np.sin(3.7*X+np.sin(4*Y))+.16*np.cos(9*X+6*Y)+.12*np.sin(15*X-16*Y)
    +.08*np.sin(25*X+17*Y)+.085*np.cos(31*Y-22*X))
for y0 in (-.22,.22):
    H-=.38*np.exp(-((Y-y0-.055*np.sin(2*X))/.1)**2)
for x,y,a,w,l in [(1.4,.23,.95,.16,.17),(2.35,-.12,-.7,.23,.22),(3.7,.92,.75,.25,.35),
                  (5,.17,.99,.15,.62),(6.2,.3,-.85,.22,.5),(8.1,.2,.84,.19,.8),(9.3,1.1,.81,.16,.35)]:
    H+=a*np.exp(-((X-x)/w)**2-((Y-y)/l)**2)
H=np.clip(H*np.clip((X-.32)/.65,0,1),-1,1).astype('<f4')
del X,Y
def ground(x,y,amp):
    u=np.clip((x+3)*20,0,599.99999);v=np.clip((y+5)*20,0,519.99999)
    i=np.int32(u);j=np.int32(v);a=u-i;b=v-j
    return amp*((1-a)*(1-b)*H[j,i]+a*(1-b)*H[j,i+1]+(1-a)*b*H[j+1,i]+a*b*H[j+1,i+1])

def model(p):
    wheels=tendons=''
    for k,s in [(1,'L'),(-1,'R')]:
        wheels+=f"""
        <site name="top{s}" pos=".118 {.161*k} .236" size=".002"/>
        <body name="link{s}" pos=".055 {.161*k} .078">
          <joint name="arm{s}" type="hinge" axis="0 1 0" range="-.235 .14" damping=".035"/>
          <inertial pos=".058 0 -.0065" mass=".32" diaginertia=".00008 .00041 .00041"/>
          <site name="end{s}" pos=".116 0 -.013" size=".002"/>
          <body name="drive{s}" pos=".116 {.05*k} -.013">
            <joint name="axle{s}" type="hinge" axis="0 1 0" damping=".001" armature=".001"/>
            <geom type="sphere" size=".065" mass="1.1" friction="{p['grip']} .002 .0001"/>
          </body>
        </body>
        <body name="caster{s}" pos="-.207 {.171*k} .05">
          <joint type="ball" damping=".0008"/>
          <geom type="sphere" size=".05" mass=".32" friction=".55 .002 .0001"/>
        </body>"""
        tendons+=f"""<spatial name="shock{s}" stiffness="{p['spring']}" damping="{p['damping']}" springlength=".191">
           <site site="top{s}"/><site site="end{s}"/>
        </spatial>"""
    a=max(.00001,p['rough']*.001)
    xml=f"""<mujoco model="R4">
      <compiler angle="radian"/>
      <option timestep=".0025" integrator="implicitfast" cone="elliptic"/>
      <default><geom solref=".009 1" condim="3"/></default>
      <asset><hfield name="soil" nrow="521" ncol="601" size="15 13 {2*a} .15"/></asset>
      <worldbody>
        <geom type="hfield" hfield="soil" pos="12 8 {-a}" friction=".12 .001 .0001"/>
        <body name="chassis"><freejoint/>
          <inertial pos="-.03 0 .25" mass="{p['mass']}" diaginertia=".83 .91 .57"/>
          <geom type="box" size=".25 .137 .055" pos="0 0 .185"/>
          {wheels}
        </body>
      </worldbody>
      <tendon>{tendons}</tendon>
      <actuator>
        <velocity joint="axleL" kv="3" forcerange="-2.5 2.5"/>
        <velocity joint="axleR" kv="3" forcerange="-2.5 2.5"/>
      </actuator>
    </mujoco>"""
    m=mj.MjModel.from_xml_string(xml)
    m.hfield_data[:]=(.5+.5*H.ravel()) if p['rough'] else .5
    return m

# Ray-cylinder intersection in the tilted scanner plane. Scan angles follow the field mount.
angles=np.arange(720)*math.pi/360-math.pi
vectors=np.array([np.cos(angles),-np.sin(angles),np.zeros(720)])
posts=np.array([(x,y) for y in [-2.8,-4.6,-6.4,3.8,5.6,7.4,9.2,11,13,15,17,19]
                for lo,hi in ([(-5,31)] if y<0 else [(-6,3),(22,35)]) for x in range(lo,hi,2)])
def scan(d,tx,ty,amp,noise,rng):
    rot=d.xmat[1].reshape(3,3)
    x,y,z=d.qpos[:3]+rot@np.array([.226,0,.715])
    dx,dy,dz=rot@vectors
    rr=np.full(720,12.)
    # Nearby stakes subtend only a few beams.
    for sx,sy in posts[(posts[:,0]-x)**2+(posts[:,1]-y)**2<144]:
        j=round((math.pi-math.atan2(sy-y,sx-x))*360/math.pi)
        yaw=math.atan2(rot[1,0],rot[0,0])
        j+=round(yaw*360/math.pi)
        for i in range(j-4,j+5):
            i%=720
            u=sx-x;v=sy-y;b=u*dx[i]+v*dy[i];c=u*dy[i]-v*dx[i];a=1-dz[i]**2
            disc=.025**2*a-c*c
            if b>0 and disc>=0:
                t=(b-math.sqrt(disc))/a
                if 0<z+t*dz[i]<.94:rr[i]=min(rr[i],t)
    u=tx-x;v=ty-y;b=u*dx+v*dy;c=u*dy-v*dx;a=1-dz**2
    disc=.2**2*a-c*c;t=(b-np.sqrt(np.maximum(0,disc)))/a
    base=ground(tx,ty,amp)
    hit=(b>0)&(disc>=0)&(z+t*dz>base)&(z+t*dz<base+1.72)
    rr[hit]=np.minimum(rr[hit],t[hit])
    down=dz<-(z-amp)/12
    if down.any():
        # March down-facing rays through the terrain height envelope.
        ix=np.where(down)[0]
        for step in np.linspace(-amp,amp,25):
            t=(z+step)/(-dz[ix])
            hs=ground(x+t*dx[ix],y+t*dy[ix],amp)
            rr[ix]=np.where(hs>=-step,np.minimum(t,rr[ix]),rr[ix])
    ok=rr<12
    rr[ok]+=rng.normal(0,noise,np.count_nonzero(ok))
    rr[~ok]=np.inf
    return rr.tolist()

