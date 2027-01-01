import * as T from 'three'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
import {STLLoader} from 'three/examples/jsm/loaders/STLLoader.js'
let scene=new T.Scene(), camera=new T.PerspectiveCamera(36,1,.01,10000), renderer=new T.WebGLRenderer({antialias:true})
document.body.appendChild(renderer.domElement)
renderer.setClearColor(0x191825)
renderer.setPixelRatio(Math.min(2,devicePixelRatio))
let g=new STLLoader().parse(Uint8Array.from(atob(document.querySelector('#stl').textContent),c=>c.charCodeAt(0)).buffer)
g.center();g.rotateX(-Math.PI/2);g.computeBoundingSphere()
let radius=g.boundingSphere.radius, mat=new T.MeshStandardMaterial({color:0xbba4ff,roughness:.48,metalness:.18})
scene.add(new T.Mesh(g,mat),new T.HemisphereLight(0xfffaff,0x737084,1.9))
for(let [x,y,z] of [[4,6,3],[-3,1,-4]]){
 let light=new T.DirectionalLight(0xffffff,2);light.position.set(x,y,z);scene.add(light)
}
camera.position.set(1,.7,3.5).multiplyScalar(radius)
let orbit=new OrbitControls(camera,renderer.domElement)
function draw(){renderer.render(scene,camera)}
orbit.addEventListener('change',draw)
window.onresize=()=>{camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();renderer.setSize(innerWidth,innerHeight);draw()}
window.onresize();orbit.update()
document.querySelector('button').onclick=()=>{mat.wireframe=!mat.wireframe;draw()}
document.querySelector('select').onchange=e=>{mat.color.set(e.target.value);mat.metalness=e.target.selectedIndex==2?.85:.06;draw()}
