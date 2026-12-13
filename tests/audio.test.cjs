const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const scope={window:{atob:text=>Buffer.from(text,'base64').toString('binary')}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../assets/audio.js'),'utf8'),scope);
const {Soundscape}=scope.window.SCAIAudio;
class Param{
 constructor(){this.value=1;this.calls=[];}
 cancelScheduledValues(time){this.calls.push(['cancel',time]);}
 setValueAtTime(value,time){this.value=value;this.calls.push(['set',value,time]);}
 linearRampToValueAtTime(value,time){this.value=value;this.calls.push(['ramp',value,time]);}
 setTargetAtTime(value,time,speed){this.value=value;this.calls.push(['target',value,time,speed]);}
}
class Node{
 constructor(){this.gain=new Param();this.playbackRate=new Param();this.connected=[];}
 connect(node){this.connected.push(node);}
 disconnect(){this.connected=[];}
 start(time,offset=0){this.started=time;this.startOffset=offset;}
 stop(time){this.stopped=true;this.stoppedAt=time;}
}
class Context{
 constructor(){this.currentTime=0;this.state='suspended';this.destination={};this.decoded=0;this.buffers=[];}
 async resume(){this.state='running';}
 async suspend(){this.state='suspended';}
 async close(){this.state='closed';}
 async decodeAudioData(){this.decoded++;return{duration:4};}
 createGain(){return new Node();}
 createBufferSource(){const node=new Node();this.buffers.push(node);return node;}
}
function fixture(saved='false'){
 const ctx=new Context(),storage={value:saved,getItem(){return this.value},setItem(k,v){this.value=v}},tracks={};
 for(const key of ['escritorioMusic','galpaoMusic','glassOpen','glassClose','shutterOpen','shutterClose','motorIdle','motorDrive','motorHorn'])tracks[key]={data:'AA==',duration:3.5};
 let created=0;const sound=new Soundscape({tracks,storage,contextFactory:()=>{created++;return ctx;}});
 return{sound,ctx,storage,created:()=>created};
}

test('o primeiro gesto carrega apenas dois loops musicais uma só vez e novos gestos não duplicam as fontes',async()=>{
 const f=fixture();assert.equal(f.created(),0);
 await Promise.all([f.sound.unlock(),f.sound.unlock(),f.sound.unlock()]);
 assert.equal(f.created(),1);assert.equal(f.ctx.decoded,9);assert.equal(f.sound.sources.length,2);assert.equal(f.sound.doorVoices.size,0);assert.equal(f.sound.vehicleVoices.size,0);
 for(const source of f.sound.sources){assert.equal(source.loop,true);assert.equal(source.loopEnd,3.5);assert.equal(source.started,.06);}
 await f.sound.unlock();assert.equal(f.ctx.decoded,9);assert.equal(f.sound.sources.length,2);
});

test('transição mantém potência e pode ser invertida no meio sem reiniciar ou saltar os ganhos',async()=>{
 const {sound,ctx}=fixture();await sound.unlock();ctx.currentTime=10;sound.update(2);
 assert.equal(sound.zone,'warehouse');assert.equal(sound.blendAt(10),0);assert.ok(Math.abs(sound.blendAt(11.6)-.5)<1e-9);
 ctx.currentTime=11.6;sound.update(-2);assert.equal(sound.zone,'office');
 for(const layer of sound.layers){const set=layer.gain.gain.calls.filter(call=>call[0]==='set').at(-1);assert.ok(Math.abs(set[1]-Math.SQRT1_2)<1e-7);}
 assert.equal(sound.sources.length,2);assert.equal(ctx.decoded,9);assert.ok(Math.abs(sound.blendAt(14.8))<1e-9);
});

test('a porta usa tolerância e os dois galpões mantêm a mesma música',async()=>{
 const {sound}=fixture();await sound.unlock();sound.update(.5);assert.equal(sound.zone,'office');
 sound.update(.7);const transition=sound.transition;for(const x of [.1,-.2,.4,10,40,90])sound.update(x);
 assert.equal(sound.zone,'warehouse');assert.equal(sound.transition,transition);sound.update(-.7);assert.equal(sound.zone,'office');
});

test('silenciar fica salvo; conversas reduzem a mistura e o contexto pausa e encerra corretamente',async()=>{
 const f=fixture('true');await f.sound.unlock();assert.equal(f.created(),0);f.sound.toggle();await f.sound.unlock();
 assert.equal(f.storage.value,'false');f.sound.update(-5,true);assert.equal(f.sound.buses.music.gain.value,.12);assert.equal(f.sound.buses.ambience,undefined);
 f.sound.update(-5,false);assert.equal(f.sound.buses.music.gain.value,.24);f.sound.toggle();assert.equal(f.sound.master.gain.value,0);assert.equal(f.storage.value,'true');
 await f.sound.suspend();assert.equal(f.ctx.state,'suspended');f.sound.toggle();await f.sound.unlock();assert.equal(f.ctx.state,'running');
 const sources=[...f.sound.sources];await f.sound.dispose();assert.equal(f.ctx.state,'closed');assert.equal(f.sound.sources.length,0);assert.ok(sources.every(s=>s.stopped));assert.equal(await f.sound.unlock(),false);
});

test('uma falha de decodificação não rejeita a ação do jogo e pode ser tentada novamente',async()=>{
 const f=fixture();f.ctx.decodeAudioData=async()=>{throw new Error('decode')};assert.equal(await f.sound.unlock(),false);assert.equal(f.sound.failed,true);
 assert.equal(f.sound.sources.length,0);f.ctx.decodeAudioData=async()=>({duration:4});f.sound.toggle();await f.sound.unlock();assert.equal(f.sound.ready,true);assert.equal(f.sound.failed,false);
});

test('cada porta usa um único efeito, pausa por obstrução e retoma a fase sem reiniciar a música',async()=>{
 const {sound,ctx}=fixture();await sound.unlock();sound.update(.12,false,{z:0},0);
 sound.setDoorMotion({id:'glass',direction:-1,x:.12,z:0,complete:false});const first=sound.doorVoices.get('glass');
 assert.equal(first.source.buffer,sound.effectBuffers.glassClose);assert.equal(first.source.loop,true);
 sound.setDoorMotion({id:'glass',direction:-1,x:.12,z:0,complete:false});assert.equal(sound.doorVoices.get('glass'),first);
 ctx.currentTime=.4;sound.setDoorMotion({id:'glass',direction:0,x:.12,z:0,blocked:true,complete:false});assert.equal(sound.doorVoices.size,0);assert.equal(first.source.stoppedAt,.44);
 ctx.currentTime=1;sound.setDoorMotion({id:'glass',direction:-1,x:.12,z:0,complete:false});const resumed=sound.doorVoices.get('glass');assert.ok(Math.abs(resumed.source.startOffset-.4)<1e-9);
 sound.setDoorMotion({id:'glass',direction:1,x:.12,z:0,complete:false});assert.equal(sound.doorVoices.get('glass').source.buffer,sound.effectBuffers.glassOpen);assert.equal(sound.doorVoices.get('glass').source.startOffset,0);
 sound.setDoorMotion({id:'glass',direction:0,x:.12,z:0,complete:true});assert.equal(sound.doorVoices.size,0);assert.equal(sound.doors.glass.offset,0);assert.equal(sound.sources.length,2);assert.equal(ctx.decoded,9);
});

test('efeitos pendentes não tocam atrasados após a porta parar; volume diminui com a distância e sair encerra efeitos',async()=>{
 const f=fixture();f.sound.setDoorMotion({id:'shutter',direction:1,x:16.6,z:0});f.sound.setDoorMotion({id:'shutter',direction:0,x:16.6,z:0,complete:true});await f.sound.unlock();assert.equal(f.sound.doorVoices.size,0);
 f.sound.update(16.6,false,{z:0});f.sound.setDoorMotion({id:'shutter',direction:1,x:16.6,z:0});const voice=f.sound.doorVoices.get('shutter'),near=voice.volume;
 f.sound.update(50,false,{z:0});assert.ok(voice.volume<near*.1);await f.sound.dispose();assert.equal(voice.source.stopped,true);assert.equal(f.sound.effectSources.size,0);
});

test('motor parado mantém apenas marcha lenta; aceleração cresce com a velocidade e é encerrada ao parar',async()=>{
 const {sound,ctx}=fixture();await sound.unlock();sound.setVehicleState({running:true,speed:0,maxSpeed:10});
 const idle=sound.vehicleVoices.get('motorIdle');assert.equal(sound.vehicleVoices.size,1);assert.equal(idle.source.buffer,sound.effectBuffers.motorIdle);
 const levels=[];for(const speed of [1,3,6,10]){sound.setVehicleState({running:true,speed,maxSpeed:10});levels.push(sound.vehicleVoices.get('motorDrive').level);assert.equal(sound.vehicleVoices.get('motorIdle'),idle);}
 assert.ok(levels.every((v,i)=>!i||v>levels[i-1]));assert.equal(levels.at(-1),.42);
 sound.setVehicleState({running:true,speed:2,maxSpeed:10});const drive=sound.vehicleVoices.get('motorDrive');assert.ok(drive.level<levels[1]);
 ctx.currentTime=1;sound.setVehicleState({running:true,speed:0,maxSpeed:10});assert.equal(sound.vehicleVoices.size,1);assert.ok(drive.source.stopped);assert.ok(drive.source.stoppedAt<=1.01);assert.equal(idle.source.stopped,undefined);
 const count=ctx.buffers.length;for(let i=0;i<20;i++)sound.setVehicleState({running:true,speed:0,maxSpeed:10});assert.equal(ctx.buffers.length,count,'nenhum loop mudo de aceleração deve ser recriado');
});

test('ré usa seu próprio máximo; saída e silêncio param as fontes em vez de manter loops mudos',async()=>{
 const {sound,ctx}=fixture();await sound.unlock();sound.setVehicleState({running:true,speed:-5.2,maxSpeed:5.2});assert.equal(sound.vehicleVoices.get('motorDrive').level,.42);
 const before=[...sound.vehicleVoices.values()];sound.setVehicleState({running:false,speed:0,maxSpeed:10});assert.equal(sound.vehicleVoices.size,0);assert.ok(before.every(v=>v.source.stoppedAt<=ctx.currentTime+.01));
 sound.setVehicleState({running:true,speed:0,maxSpeed:10});const idle=sound.vehicleVoices.get('motorIdle');sound.toggle();assert.equal(sound.vehicleVoices.size,0);assert.ok(idle.source.stopped);
 sound.toggle();assert.equal(sound.vehicleVoices.size,1);assert.ok(sound.vehicleVoices.has('motorIdle'));await sound.dispose();assert.equal(sound.vehicleVoices.size,0);assert.equal(sound.effectSources.size,0);
});

test('um embarque e uma saída antes da decodificação terminar não produzem motor atrasado',async()=>{
 const {sound}=fixture();sound.setVehicleState({running:true,speed:0,maxSpeed:10});sound.setVehicleState({running:false,speed:0,maxSpeed:10});await sound.unlock();assert.equal(sound.vehicleVoices.size,0);
});

test('buzina mantém um único loop durante o pressionamento e para a fonte ao soltar',async()=>{
 const {sound,ctx}=fixture();await sound.unlock();sound.setVehicleState({running:false,horn:true});assert.equal(sound.vehicleVoices.size,0);
 sound.setVehicleState({running:true,speed:0,horn:true});const horn=sound.vehicleVoices.get('motorHorn'),count=ctx.buffers.length;
 assert.equal(horn.source.loop,true);assert.equal(horn.source.buffer,sound.effectBuffers.motorHorn);
 for(let i=0;i<30;i++)sound.setVehicleState({running:true,speed:0,horn:true});assert.equal(ctx.buffers.length,count);assert.equal(sound.vehicleVoices.get('motorHorn'),horn);
 ctx.currentTime=2;sound.setVehicleState({running:true,speed:0,horn:false});assert.equal(sound.vehicleVoices.has('motorHorn'),false);assert.ok(horn.source.stoppedAt<=2.01);
 horn.source.onended();assert.equal(sound.effectSources.has(horn),false);assert.equal(sound.vehicleVoices.size,1);
});

test('sair ou silenciar também encerra buzina segurada, sem afetar a música',async()=>{
 const {sound}=fixture();await sound.unlock();sound.setVehicleState({running:true,speed:4,maxSpeed:10,horn:true});assert.equal(sound.vehicleVoices.size,3);
 const horn=sound.vehicleVoices.get('motorHorn');sound.toggle();assert.equal(sound.vehicleVoices.size,0);assert.equal(horn.source.stopped,true);
 sound.toggle();assert.equal(sound.vehicleVoices.size,3);sound.setVehicleState({running:false,horn:false});assert.equal(sound.vehicleVoices.size,0);assert.equal(sound.sources.length,2);
});
