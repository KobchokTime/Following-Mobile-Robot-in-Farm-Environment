import {GLTFLoader} from './GLTFLoader.js'
import * as T from 'three'
import {OrbitControls} from './orbit.js'
T.Object3D.DEFAULT_UP.set(0,0,1)
const V=(...a)=>new T.Vector3(...a),scene=new T.Scene(),cam=new T.PerspectiveCamera(40,1,.018,70),gl=new T.WebGLRenderer({antialias:true})
const mount=document.getElementById('scene')
mount.append(gl.domElement)
gl.setPixelRatio(Math.min(devicePixelRatio,1.6))
gl.shadowMap.enabled=true;gl.shadowMap.type=T.PCFSoftShadowMap
scene.background=new T.Color(0xc1dce6);scene.fog=new T.FogExp2(0xc5dce0,.053)
let orb=new OrbitControls(cam,gl.domElement)
orb.enablePan=false;orb.minDistance=.55;orb.maxDistance=15;orb.maxPolarAngle=1.51
const sun=new T.DirectionalLight(0xfff2d7,2.35)
sun.castShadow=true;sun.shadow.mapSize.set(2048,2048)
Object.assign(sun.shadow.camera,{left:-4,right:4,top:4,bottom:-4,near:.1,far:25});sun.shadow.normalBias=.005
scene.add(sun,sun.target,new T.HemisphereLight(0xf1f7ff,0xe0d4bb,1.8))
const group=(p,x=0,y=0,z=0)=>{const a=new T.Group();p.add(a);a.position.set(x,y,z);return a}
const robot=group(scene),person=group(scene),env=group(scene)
const colors=new Map()
function material(c){if(!colors.has(c))colors.set(c,new T.MeshStandardMaterial({color:c,roughness:.76}));return colors.get(c)}
const cube=new T.BoxGeometry(),ball=new T.SphereGeometry(1,16,12),tube=new T.CylinderGeometry(1,1,1,12).rotateX(Math.PI/2)
function shape(parent,geo,c,pos,size){
 let o=new T.Mesh(geo,material(c));parent.add(o);o.position.set(...pos);o.scale.set(...size);o.castShadow=o.receiveShadow=true;return o
}
const ell=(p,c,pos,dim)=>shape(p,ball,c,pos,dim),box=(p,c,pos,dim)=>shape(p,cube,c,pos,dim)
let wheels=[robot,group(robot,.171,-.211,.065),group(robot,.171,.211,.065),group(robot,-.207,-.171,.05),group(robot,-.207,.171,.05)]
export async function load(){
 const b=await (await fetch('./robot.bin')).arrayBuffer()
 let off=0,part=-1
 const [map,human]=await Promise.all([fetch('./soil').then(r=>r.arrayBuffer()),new GLTFLoader().loadAsync('./walker.glb')])
 raster=new Float32Array(map)
 const body=human.scene;body.rotation.x=Math.PI/2
 body.scale.setScalar(1.73/1.50655)
 body.traverse(o=>{if(o.isMesh){o.castShadow=true;o.receiveShadow=true}})
 person.add(body)
 mixer=new T.AnimationMixer(body);clip=human.animations[0];mixer.clipAction(clip).play()
 for(let i=0;i<2;i++){
   const s=i?1:-1,arm=group(robot,.055,.161*s,.078)
   arms.push(arm);arm.attach(wheels[i+1])
   const shock=group(robot,.118,.161*s,.236);shocks.push(shock)
 }
 while(off<b.byteLength){
  const [g,c,n,k]=new Uint32Array(b,off,4);off+=16
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.BufferAttribute(new Float32Array(b,off,n*3),3));off+=12*n
  geo.setIndex(new T.BufferAttribute(new Uint32Array(b,off,k),1));off+=4*k
  geo.computeVertexNormals()
  part++
  let parent=wheels[g],o=new T.Mesh(geo,material(c))
  const side=part>=43?1:0
  if([35,36,39,41,49,50,53,55].includes(part))parent=arms[side]
  if((part>=59&&part<=70)||(part>=73&&part<=84)){
   const i=part>=73?1:0
   parent=shocks[i]
   const kind=part-i*14
   geo.translate(-.118,i?-.161:.161,-.236);geo.rotateY(Math.atan2(.053,.171))
   if(kind===70){coils[i]=o}
   if([62,63,64,65,67].includes(kind))rods[i].push(o)
  }else{
    parent.updateWorldMatrix(true,false);o.position.copy(parent.getWorldPosition(V())).negate()
  }
  o.castShadow=o.receiveShadow=true;parent.add(o)
 }
}
const arms=[],shocks=[],coils=[],rods=[[],[]]
let raster,mixer,clip,amplitude=0,history=[],walking=[]
function height(x,y){
 const i=Math.max(0,Math.min(599.999,(x+3)*20)),j=Math.max(0,Math.min(519.999,(y+5)*20)),p=Math.floor(j)*601+Math.floor(i),a=i%1,b=j%1
 return amplitude*((1-a)*(1-b)*raster[p]+a*(1-b)*raster[p+1]+(1-a)*b*raster[p+601]+a*b*raster[p+602])
}
const land=new T.PlaneGeometry(30,26,600,520)
land.translate(12,8,0)
const pos=land.attributes.position,soilColors=new Float32Array(pos.count*3)
land.setAttribute('color',new T.BufferAttribute(soilColors,3))
const grit=new Uint8Array(512*512*4)
let randomGrain=367
for(let i=0;i<grit.length;i+=4){
 randomGrain=randomGrain*16807%2147483647
 const level=135+Math.round(120*randomGrain/2147483647)
 grit.set([level,level,level,255],i)
}
const dust=new T.DataTexture(grit,512,512,T.RGBAFormat)
dust.wrapS=dust.wrapT=T.RepeatWrapping;dust.repeat.set(18,15.6)
dust.magFilter=T.LinearFilter;dust.generateMipmaps=true;dust.minFilter=T.LinearMipmapLinearFilter;dust.needsUpdate=true
const dirt=new T.Mesh(land,new T.MeshStandardMaterial({map:dust,vertexColors:true,roughness:1}))
dirt.receiveShadow=true;scene.add(dirt)
const subsoil=box(scene,0x957252,[9,5,-.13],[80,65,.12]);subsoil.castShadow=false
export function terrain(mm){
 amplitude=mm*.001
 let seed=3227
 for(let i=0;i<pos.count;i++){
   const z=raster[(520-Math.floor(i/601))*601+i%601]
   pos.setZ(i,z*amplitude)
   seed=seed*16807%2147483647
   const shade=.75+.32*seed/2147483647+.45*z*mm/26
   soilColors.set([.37*shade,.216*shade,.112*shade],3*i)
 }
 land.attributes.color.needsUpdate=pos.needsUpdate=true;land.computeVertexNormals()
}
let seed=3
function rand(){seed=seed*16807%2147483647;return seed/2147483647}
function scatter(geo,c,list,shadow=false){
 const mesh=new T.InstancedMesh(geo,material(c),list.length),dummy=new T.Object3D()
 list.forEach(([x,y,z,a,b,h,r=0],i)=>{dummy.position.set(x,y,z);dummy.scale.set(a,b,h);dummy.rotation.z=r;dummy.updateMatrix();mesh.setMatrixAt(i,dummy.matrix)})
 mesh.receiveShadow=true;mesh.castShadow=shadow;scene.add(mesh)
}
let beds=[],leaves=[[],[],[]],stakes=[],rails=[],paint=[],trunks=[],crowns=[],fruit=[]
for(let y of [-2.8,-4.6,-6.4,3.8,5.6,7.4,9.2,11,13,15,17,19]){
 let start=y<0?-5:-6, end=y<0?31:3
 for(let [a,b] of (y<0?[[start,end]]:[[start,end],[22,35]])){
  beds.push([(a+b)/2,y,.025,b-a,1.15,.056])
  for(let x=a;x<b;x+=.29)for(let sign of [-1,1]){
   let cy=y+.245*sign+rand()*.1
   for(let j=0;j<4;j++)leaves[j%3].push([x+rand()*.14,cy+rand()*.18-.09,.18+rand()*.1,.22,.128,.14+rand()*.17,rand()*6])
  }
  for(let x=a;x<b;x+=2)stakes.push([x,y,.47,.045,.045,.94])
  for(let z of [.35,.8])rails.push([(a+b)/2,y,z,b-a,.026,.027])
 }
}
for(let x=-7;x<=34;x+=3.1)for(let y of [-9,21]){
 trunks.push([x,y,1,.17,.17,2])
 for(let j=0;j<6;j++)crowns.push([x+rand()*2-1,y+rand()*2-1,2+rand()*1.4,1.4,1.2,1.52,rand()*6])
}
for(let i=-4;i<30;i++)for(let y of [-1.67,3.08])paint.push([i,y,.004,.55,.054,.005])
scatter(cube,0x79573c,beds);scatter(cube,0x836848,stakes,true);scatter(cube,0x9a825e,rails)
scatter(cube,0xfff5d6,paint);scatter(tube,0x765035,trunks)
scatter(new T.DodecahedronGeometry(1),0x487343,crowns)
leaves.forEach((arr,i)=>scatter(new T.IcosahedronGeometry(1),[0x446a36,0x70943e,0x99b552][i],arr,true))
for(let i=0;i<30;i+=2){
 const cv=document.createElement('canvas');cv.width=256;cv.height=112;const h=cv.getContext('2d')
 h.fillStyle='#234544';h.fillRect(0,0,256,112);h.fillStyle='white';h.font='bold 68px Arial';h.fillText(i+' m',30,80)
 const m=new T.CanvasTexture(cv);m.colorSpace=T.SRGBColorSpace
 const sign=new T.Mesh(new T.PlaneGeometry(.48,.21),new T.MeshBasicMaterial({map:m,side:T.DoubleSide}))
 sign.position.set(i,-1.88,.26);sign.rotation.set(Math.PI/2,Math.PI,0);scene.add(sign)
 box(scene,0x46545b,[i,-1.88,.08],[.04,.04,.16])
}
const scan=group(scene),fov=group(scene)
let scanPos=new Float32Array(720*3),scanGeo=new T.BufferGeometry()
scanGeo.setAttribute('position',new T.BufferAttribute(scanPos,3))
let points=new T.Points(scanGeo,new T.PointsMaterial({color:0x04fff6,size:.023,depthTest:false,transparent:true,opacity:.92}))
points.frustumCulled=false;scan.add(points)
const arc=new T.RingGeometry(.27,.294,56),ring=new T.Mesh(arc,new T.MeshBasicMaterial({color:0xff7026,side:T.DoubleSide}))
ring.position.z=.012;person.add(ring)
let guide=new T.Line(new T.BufferGeometry(),new T.LineDashedMaterial({color:0xfdfbe8,dashSize:.13,gapSize:.1}))
let trail=new T.Line(new T.BufferGeometry(),new T.LineBasicMaterial({color:0x037f76}))
scene.add(guide,trail)
let line=new T.Line(new T.BufferGeometry(),new T.LineDashedMaterial({color:0x1d746d,dashSize:.065,gapSize:.035}));fov.add(line)
let view='orbit',on=true,last=null,tick=-1
export function route(frames){
 history=frames;walking=[];let dist=0
 frames.forEach((r,i)=>{walking.push(dist);dist+=r[12]*.05})
 for(let [l,i] of [[guide,9],[trail,1]]){
  l.geometry.dispose();l.geometry=new T.BufferGeometry().setFromPoints(frames.map(r=>V(r[i],r[i+1],height(r[i],r[i+1])+.012)));l.computeLineDistances()
 }
 tick=-1
}
export function camera(m){view=m;last=null}
export function lidar(b){on=b;tick=-1}
function depth(r){
 const x=r[1]+.226*Math.cos(r[8]),y=r[2]+.226*Math.sin(r[8])
 let hits=0
 const idx=Math.max(0,Math.min(600,Math.round(r[0]*10)*2))
 for(let [j,t] of history[idx]?.[35]||[]){
  const a=Math.PI-j*Math.PI/360
  const point=V(.226+t*Math.cos(a),t*Math.sin(a),.715).applyQuaternion(robot.quaternion).add(robot.position)
  scanPos.set(point.toArray(),3*hits++)
 }
 scanGeo.setDrawRange(0,hits);scanGeo.attributes.position.needsUpdate=true
 line.geometry.dispose();line.geometry=new T.BufferGeometry().setFromPoints([V(x+2*Math.cos(r[8]-.611),y+2*Math.sin(r[8]-.611),.014),V(x,y,.014),V(x+2*Math.cos(r[8]+.611),y+2*Math.sin(r[8]+.611),.014)]);line.computeLineDistances()
}
const sensor=new T.PerspectiveCamera(2*Math.atan(Math.tan(35*Math.PI/180)*.75)*180/Math.PI,4/3,.035,55)
const target=new T.WebGLRenderTarget(640,480,{samples:2})
target.texture.colorSpace=T.SRGBColorSpace
const rgb=document.createElement('canvas');rgb.width=640;rgb.height=480
const ctx=rgb.getContext('2d'),pixels=new Uint8Array(640*480*4),pic=ctx.createImageData(640,480)
function sensorPose(){
 sensor.position.set(.204,0,.855).applyQuaternion(robot.quaternion).add(robot.position)
 sensor.up.set(0,0,1).applyQuaternion(robot.quaternion)
 sensor.lookAt(sensor.position.clone().add(V(1,0,0).applyQuaternion(robot.quaternion)))
}
function actor(r,distance){
 robot.position.set(r[1],r[2],r[3]);robot.quaternion.set(r[5],r[6],r[7],r[4])
 person.position.set(r[9],r[10],height(r[9],r[10]));person.rotation.z=r[11]+Math.PI/2
 mixer.setTime(distance/1.35*clip.duration)
}
export async function capture(r,distance){
 actor(r,distance);sensorPose()
 const hidden=[guide,trail,scan,fov,ring,robot],visible=hidden.map(o=>o.visible)
 hidden.forEach(o=>o.visible=false)
 sun.target.position.copy(robot.position);sun.position.copy(robot.position).add(V(4,-3,7))
 gl.setRenderTarget(target);gl.render(scene,sensor)
 gl.readRenderTargetPixels(target,0,0,640,480,pixels)
 gl.setRenderTarget(null);hidden.forEach((o,i)=>o.visible=visible[i])
 for(let y=0;y<480;y++)pic.data.set(pixels.subarray(y*2560,(y+1)*2560),(479-y)*2560)
 ctx.putImageData(pic,0,0)
 return new Promise(resolve=>rgb.toBlob(resolve,'image/jpeg',.92))
}
export function preview(canvas,boxes){
 const g=canvas.getContext('2d');g.drawImage(rgb,0,0)
 g.lineWidth=4;g.strokeStyle='#40ff9b';g.font='bold 20px monospace';g.fillStyle='#40ff9b'
 for(let [x,y,x2,y2,c] of boxes){g.strokeRect(x,y,x2-x,y2-y);g.fillText('person '+(c/1000).toFixed(2),x+5,Math.max(y+24,27))}
}
let w=0,h=0
export function draw(r){
 if(w!==mount.clientWidth||h!==mount.clientHeight){w=mount.clientWidth;h=mount.clientHeight;gl.setSize(w,h);cam.aspect=w/h}
 const ii=Math.min(600,Math.floor(r[0]*20))
 actor(r,(walking[ii]||0)+r[12]*(r[0]-ii*.05))
 for(let i=0;i<2;i++){
   const angle=r[i?25:26]
   arms[i].rotation.y=angle
   wheels[i+1].rotation.y=r[i?18:19]
   const p=V(.116,0,-.013).applyQuaternion(arms[i].quaternion).add(arms[i].position).sub(shocks[i].position)
   shocks[i].rotation.y=-Math.atan2(p.x,-p.z)
   const stretch=p.length()-Math.hypot(.053,.171)
   for(let o of rods[i])o.position.z=-stretch
   coils[i].scale.z=1+stretch/.119;coils[i].position.z=.031*stretch/.119
   wheels[i+3].rotation.y=r[i?18:19]*1.3
 }
 scan.visible=on&&view!=='shock';fov.visible=on&&view!=='cam'&&view!=='shock';ring.visible=guide.visible=trail.visible=view!=='cam'&&view!=='shock'
 if(on&&Math.round(r[0]*20)!==tick){tick=Math.round(r[0]*20);depth(r)}
 trail.geometry.setDrawRange(0,1+Math.floor(r[0]*20))
 let center=V(r[1]+.67*Math.cos(r[8]),r[2]+.67*Math.sin(r[8]),.74)
 sun.target.position.copy(center);sun.position.copy(center).add(V(4,-3,7))
 cam.up.set(0,0,1);orb.enabled=view==='orbit';cam.fov=40
 if(view==='orbit'){
  if(!last)cam.position.copy(center).add(V(2.65,-3.78,1.95).multiplyScalar(Math.max(1,1.33/cam.aspect)))
  else cam.position.add(center.clone().sub(last))
  orb.target.copy(center);orb.update()
 }else if(view==='shock'){
  const local=(x,y,z)=>V(x,y,z).applyQuaternion(robot.quaternion).add(robot.position)
  cam.position.copy(local(.43,-.71,.335));cam.lookAt(local(.119,-.112,.147))
 }else if(view==='cam'){
  cam.fov=2*Math.atan(Math.tan(35*Math.PI/180)/cam.aspect)*180/Math.PI
  sensorPose();cam.position.copy(sensor.position);cam.quaternion.copy(sensor.quaternion)
 }else{
  cam.up.set(1,0,0);cam.position.set(center.x,center.y,8);cam.lookAt(center)
 }
 last=center;cam.updateProjectionMatrix();gl.render(scene,cam)
}
orb.addEventListener('change',()=>{if(view==='orbit')gl.render(scene,cam)})
