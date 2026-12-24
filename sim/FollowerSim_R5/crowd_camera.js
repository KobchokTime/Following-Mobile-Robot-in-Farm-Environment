
const guest=group(scene),oak=group(scene)
let otherMixer,otherClip,coats=[]
export async function setup(){
 await load()
 const asset=await new GLTFLoader().loadAsync('./walker.glb')
 const body=asset.scene
 body.rotation.x=Math.PI/2;body.scale.setScalar(1.73/1.50655)
 body.traverse(o=>{if(o.isMesh){
   o.material=o.material.clone();coats.push([o.material,o.material.color.clone()])
   o.castShadow=o.receiveShadow=true
 }})
 guest.add(body)
 otherMixer=new T.AnimationMixer(body);otherClip=asset.animations[0];otherMixer.clipAction(otherClip).play()
 shape(oak,tube,0x684123,[0,0,1.3],[1,1,2.6])
 for(let j=0;j<5;j++)ell(oak,0x487343,[2*Math.sin(1.26*j),2*Math.cos(1.26*j),2.9],[4,4,.77])
}
export function light(scale){
 sun.intensity=2.35*scale
 scene.children.forEach(o=>{if(o.isHemisphereLight)o.intensity=1.8*scale})
}
export function snap(s,v){
 const [a,b,angle,walk]=v.guest
 guest.position.set(a,b,height(a,b));guest.rotation.z=angle+Math.PI/2
 otherMixer.setTime(walk/1.35*otherClip.duration)
 for(const [mat,c] of coats){
   mat.color.copy(c)
   if(s!=='twin')mat.color.multiply(new T.Color(0xff632f))
 }
 oak.visible=!!v.tree
 if(v.tree){let [x,y,r]=v.tree;oak.position.set(x,y,height(x,y));oak.scale.set(r,r,1)}
 return capture(v.pose,v.travel)
}
