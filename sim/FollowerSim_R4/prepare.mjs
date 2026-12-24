import fs from 'node:fs'
import {MeshoptSimplifier as S} from 'meshoptimizer'
await S.ready
let base='../thesis_robot_cad/Follower_Detail_R3/Follower_R3'
let {parts,palette}=JSON.parse(fs.readFileSync(base+'.json','utf8'))
let raw=fs.readFileSync(base+'.meshbin'),i=0,arr=[],total=0
for(let [n,c] of parts){
 const count=raw.readUInt32LE(i+24),k=raw.readUInt32LE(i+28);i+=32
 let v=new Float32Array(raw.buffer,raw.byteOffset+i,3*count);i+=count*12
 let f=new Uint32Array(raw.buffer,raw.byteOffset+i,3*k);i+=k*12
 const front=/^(RH|LH).*?(rubber tread|Motor drum|Bead|Cover|End cap)/.test(n)
 const rear=/Rubber running band|Caster hub/.test(n)
 let group=front?(n.startsWith('RH')?1:2):rear?(n.endsWith('001')?4:3):0
 for(let j=0;j<v.length;j++)v[j]*=.001
 let [idx]=k>80?S.simplify(f,v,3,Math.floor(k*.046)*3,.0013,['ErrorAbsolute']):[f]
 let [map,len]=S.compactMesh(idx),p=new Float32Array(len*3)
 for(let j=0;j<count;j++)if(map[j]<len)p.set(v.subarray(j*3,j*3+3),map[j]*3)
 arr.push(Buffer.from(new Uint32Array([group,parseInt(palette[c],16),len,idx.length]).buffer),Buffer.from(p.buffer),Buffer.from(idx.buffer,idx.byteOffset,idx.byteLength))
 total+=idx.length/3
}
fs.writeFileSync('web/robot.bin',Buffer.concat(arr))
for(const [src,dst] of [['build/three.module.min.js','three.js'],['examples/jsm/controls/OrbitControls.js','orbit.js'],['LICENSE','THREE-LICENSE.txt']])fs.copyFileSync('node_modules/three/'+src,'web/'+dst)
console.log({total,parts:parts.length})
