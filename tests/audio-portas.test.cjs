const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const c={window:{}};for(const file of ['assets/galpao.js','assets/empilhadeira.js','engine3d.js'])vm.runInNewContext(fs.readFileSync(path.join(__dirname,'..',file),'utf8'),c);
const {SCAI3D:{Engine},SCAIWarehouse:hall,SCAIForklift:car}=c.window;
function engine(){const signals=[];return Object.assign(Object.create(Engine.prototype),{signals,canvas:{width:1365,height:864},player:{x:-1.1,z:0,dir:Math.PI/2},events:{onDoorMotion:e=>signals.push({...e})},keys:{},t:0,walkDistance:0,yaw:0,cameraScale:1,cameraNear:.12,cameraPadding:.22,door:{open:0,target:0},shutter:{open:0,target:0},forklift:car.create()});}
function tick(e,n){for(let i=0;i<n;i++)e.update(1/60);}
const events=(e,id)=>e.signals.filter(s=>s.id===id);

for(const id of ['glass','shutter'])test(`${id}: som acompanha movimento real, para ao bloquear e concluir, e retoma sem novos comandos`,()=>{
 const e=engine(),door=id==='glass'?e.door:e.shutter,away=id==='glass'?-1.1:15.9;
 Object.assign(e.player,{x:away,z:id==='glass'?0:3.07});tick(e,30);assert.equal(events(e,id).length,0);
 door.target=1;tick(e,6);assert.equal(events(e,id).at(-1).direction,1);const count=events(e,id).length;tick(e,6);assert.equal(events(e,id).length,count);
 tick(e,180);assert.equal(door.open,1);assert.equal(events(e,id).at(-1).direction,0);assert.equal(events(e,id).at(-1).complete,true);
 door.target=0;tick(e,6);assert.equal(events(e,id).at(-1).direction,-1);
 Object.assign(e.player,{x:id==='glass'?.12:hall.layout.gateX,z:0});tick(e,180);assert.equal(door.blocked,true);assert.equal(events(e,id).at(-1).direction,0);assert.equal(events(e,id).at(-1).blocked,true);
 const held=door.open,paused=events(e,id).length;tick(e,30);assert.equal(door.open,held);assert.equal(events(e,id).length,paused);
 Object.assign(e.player,{x:id==='glass'?1.1:18,z:0});tick(e,1);assert.equal(events(e,id).at(-1).direction,-1);tick(e,180);assert.equal(door.open,0);assert.equal(events(e,id).at(-1).direction,0);assert.equal(events(e,id).at(-1).complete,true);
});

test('inverter a porta troca o sentido; pausa de diálogo interrompe o som mesmo sem obstrução',()=>{
 const e=engine();e.door.target=1;tick(e,12);e.door.target=0;tick(e,1);assert.equal(events(e,'glass').at(-1).direction,-1);
 e.events.isBlocked=()=>true;tick(e,6);assert.equal(events(e,'glass').at(-1).direction,0);assert.equal(events(e,'glass').at(-1).complete,false);
 e.events.isBlocked=()=>false;tick(e,1);assert.equal(events(e,'glass').at(-1).direction,-1);
});

test('empilhadeira no vão também interrompe o ruído metálico até liberar passagem',()=>{
 const e=engine();e.shutter.open=1;e.shutter.target=0;Object.assign(e.player,{x:15.9,z:3.07});Object.assign(e.forklift,{x:hall.layout.gateX,z:0});tick(e,180);
 assert.equal(e.shutter.blocked,true);assert.equal(events(e,'shutter').at(-1).direction,0);
 Object.assign(e.forklift,{x:40,z:-20});tick(e,1);assert.equal(events(e,'shutter').at(-1).direction,-1);
});
