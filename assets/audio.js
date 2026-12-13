/* SCAI: loops pré-renderizados, relógio de áudio independente do FPS e troca suave de ambiente. */
(function(global){
  'use strict';
  const clamp=x=>Math.max(0,Math.min(1,x));
  const slots=[['escritorioMusic','office'],['galpaoMusic','warehouse']];
  const doorClips={glass:{1:'glassOpen','-1':'glassClose'},shutter:{1:'shutterOpen','-1':'shutterClose'}};
  class Soundscape{
    constructor(options={}){
      this.tracks=options.tracks||global.SCAIAudioTracks;
      this.contextFactory=options.contextFactory||(()=>new (global.AudioContext||global.webkitAudioContext)({sampleRate:24000,latencyHint:'playback'}));
      this.onChange=options.onChange||(()=>{});this.zone='office';this.ducked=false;
      this.ready=false;this.failed=false;this.disposed=false;this.context=null;this.loading=null;this.sources=[];this.nodes=[];
      this.doors={};this.doorVoices=new Map();this.effectSources=new Set();this.listener={x:-5.2,z:0,yaw:0};
      this.vehicleState={running:false,speed:0,maxSpeed:10};this.vehicleVoices=new Map();
      this.blend=0;this.transition=null;this.fadeSeconds=3.2;this.muted=false;
      try{this.storage=options.storage||global.localStorage;this.muted=this.storage?.getItem('SCAI_AUDIO_MUTED')==='true';}catch(e){}
      this.notify();
    }
    notify(){this.onChange({muted:this.muted,ready:this.ready,failed:this.failed,zone:this.zone});}
    async unlock(){
      if(this.disposed||this.failed||this.muted)return false;
      try{
        if(!this.context)this.context=this.contextFactory();
        const ctx=this.context;
        // Resume inside the trusted input handler, before waiting for file decoding.
        const resumed=ctx.state==='running'?Promise.resolve():ctx.resume();
        if(!this.ready&&!this.loading)this.loading=this.load(ctx).finally(()=>{this.loading=null;});
        await Promise.all([resumed,this.loading||Promise.resolve(this.ready)]);return this.ready;
      }catch(e){if(!this.disposed){this.failed=true;this.notify();}return false;}
    }
    async load(ctx){
      const keys=[...slots.map(([key])=>key),...Object.values(doorClips).flatMap(clips=>Object.values(clips)),'motorIdle','motorDrive','motorHorn'];
      const decoded=Object.fromEntries(await Promise.all(keys.map(async key=>{
        const track=this.tracks[key],binary=global.atob(track.data),bytes=new Uint8Array(binary.length);
        for(let i=0;i<binary.length;i++)bytes[i]=binary.charCodeAt(i);
        return[key,await ctx.decodeAudioData(bytes.buffer)];
      })));
      if(this.disposed||ctx!==this.context)return false;
      this.master=ctx.createGain();this.master.gain.value=0;this.master.connect(ctx.destination);
      this.buses={music:ctx.createGain(),effects:ctx.createGain()};
      this.effectBuffers=decoded;
      this.nodes=[this.master,...Object.values(this.buses)];
      Object.values(this.buses).forEach(bus=>bus.connect(this.master));
      this.blend=this.zone==='warehouse'?1:0;this.transition=null;
      this.layers=slots.map(([key,zone])=>{
        const gain=ctx.createGain(),source=ctx.createBufferSource();
        gain.gain.value=zone==='office'?Math.cos(this.blend*Math.PI/2):Math.sin(this.blend*Math.PI/2);
        source.buffer=decoded[key];source.loop=true;source.loopEnd=Math.min(this.tracks[key].duration,decoded[key].duration);
        source.connect(gain);gain.connect(this.buses.music);this.nodes.push(gain);
        this.sources.push(source);return{zone,gain};
      });
      const start=ctx.currentTime+.06;this.sources.forEach(source=>source.start(start));
      this.ready=true;this.applyDucking();this.applyMute();
      for(const id of Object.keys(this.doors))this.syncDoorVoice(id);
      this.syncVehicleAudio();
      this.notify();return true;
    }
    blendAt(now){
      if(!this.transition)return this.blend;
      const {from,to,start,end}=this.transition,p=clamp((now-start)/(end-start)),smooth=p*p*(3-2*p);
      return from+(to-from)*smooth;
    }
    crossfade(){
      if(!this.ready)return;
      const now=this.context.currentTime,from=this.blendAt(now),to=this.zone==='warehouse'?1:0;
      this.transition={from,to,start:now,end:now+this.fadeSeconds};this.blend=to;
      for(const layer of this.layers){
        const value=b=>layer.zone==='office'?Math.cos(b*Math.PI/2):Math.sin(b*Math.PI/2),param=layer.gain.gain;
        // Short ramps can be cancelled and reversed safely halfway through a crossing.
        param.cancelScheduledValues(now);param.setValueAtTime(value(from),now);
        for(let i=1;i<=64;i++){const p=i/64,b=from+(to-from)*p*p*(3-2*p);param.linearRampToValueAtTime(value(b),now+this.fadeSeconds*p);}
      }
    }
    setDoorMotion(event){
      if(this.disposed||!doorClips[event.id])return;
      const state=this.doors[event.id]||(this.doors[event.id]={offset:0,lastDirection:0});
      Object.assign(state,event);this.syncDoorVoice(event.id);
    }
    stopDoorVoice(id){
      const voice=this.doorVoices.get(id);if(!voice)return;
      const now=this.context.currentTime,state=this.doors[id];
      state.offset=state.complete?0:(voice.offset+Math.max(0,now-voice.started))%voice.duration;
      state.lastDirection=state.complete?0:voice.direction;
      const param=voice.envelope.gain;param.cancelScheduledValues(now);
      param.setValueAtTime(clamp((now-voice.started)/.035),now);param.linearRampToValueAtTime(0,now+.035);
      voice.source.stop(now+.04);this.doorVoices.delete(id);
    }
    syncDoorVoice(id){
      if(!this.ready)return;
      const state=this.doors[id],old=this.doorVoices.get(id);
      if(old&&old.direction!==state.direction)this.stopDoorVoice(id);
      if(!state.direction||this.doorVoices.has(id))return;
      const ctx=this.context,key=doorClips[id][state.direction],source=ctx.createBufferSource(),envelope=ctx.createGain(),spatial=ctx.createGain();
      const pan=ctx.createStereoPanner?.(),duration=Math.min(this.tracks[key].duration,this.effectBuffers[key].duration),now=ctx.currentTime;
      const offset=state.lastDirection===state.direction?state.offset%duration:0;
      source.buffer=this.effectBuffers[key];source.loop=true;source.loopEnd=duration;
      source.connect(envelope);envelope.connect(spatial);if(pan){spatial.connect(pan);pan.connect(this.buses.effects);}else spatial.connect(this.buses.effects);
      envelope.gain.setValueAtTime(0,now);envelope.gain.linearRampToValueAtTime(1,now+.035);
      const voice={source,envelope,spatial,pan,direction:state.direction,offset,started:now,duration};
      this.doorVoices.set(id,voice);this.effectSources.add(voice);this.positionDoorVoice(id,voice,true);
      source.onended=()=>this.releaseEffectVoice(voice);
      source.start(now,offset);
    }
    positionDoorVoice(id,voice,initial=false){
      const state=this.doors[id],p=this.listener,dx=state.x-p.x,dz=state.z-p.z,distance=Math.hypot(dx,dz),now=this.context.currentTime;
      const volume=(id==='glass'?.4:.36)/(1+(distance/7)**2),pan=(dx*Math.cos(p.yaw)-dz*Math.sin(p.yaw))/Math.max(1,distance)*.65;
      if(initial||Math.abs(volume-(voice.volume??0))>.002){
        if(initial)voice.spatial.gain.value=volume;else voice.spatial.gain.setTargetAtTime(volume,now,.09);voice.volume=volume;
      }
      if(voice.pan&&(initial||Math.abs(pan-(voice.panning??0))>.015)){
        if(initial)voice.pan.pan.value=pan;else voice.pan.pan.setTargetAtTime(pan,now,.09);voice.panning=pan;
      }
    }
    releaseEffectVoice(voice){
      voice.source.disconnect();voice.envelope.disconnect();voice.spatial?.disconnect();voice.pan?.disconnect();this.effectSources.delete(voice);
    }
    setVehicleState(state){
      if(this.disposed)return;
      this.vehicleState={running:!!state.running,speed:Number(state.speed)||0,maxSpeed:Math.max(.001,Number(state.maxSpeed)||10),horn:!!state.horn};
      this.syncVehicleAudio();
    }
    startVehicleVoice(key){
      const ctx=this.context,source=ctx.createBufferSource(),envelope=ctx.createGain(),now=ctx.currentTime;
      source.buffer=this.effectBuffers[key];source.loop=true;source.loopEnd=Math.min(this.tracks[key].duration,source.buffer.duration);
      envelope.gain.value=0;source.connect(envelope);envelope.connect(this.buses.effects);
      const voice={source,envelope,level:0,key};this.vehicleVoices.set(key,voice);this.effectSources.add(voice);
      source.onended=()=>this.releaseEffectVoice(voice);source.start(now);return voice;
    }
    stopVehicleVoice(key){
      const voice=this.vehicleVoices.get(key);if(!voice)return;
      const now=this.context.currentTime,param=voice.envelope.gain,value=param.value;
      param.cancelScheduledValues(now);param.setValueAtTime(value,now);param.linearRampToValueAtTime(0,now+.008);
      // Stop the source itself: no muted idle/acceleration loop remains running.
      voice.source.stop(now+.009);this.vehicleVoices.delete(key);
    }
    syncVehicleAudio(){
      if(!this.ready)return;
      const state=this.vehicleState;
      if(!state.running||this.muted){for(const key of [...this.vehicleVoices.keys()])this.stopVehicleVoice(key);return;}
      const ratio=clamp(Math.abs(state.speed)/state.maxSpeed);
      const idle=this.vehicleVoices.get('motorIdle')||this.startVehicleVoice('motorIdle');
      const adjust=(voice,level,pitch)=>{
        if(Math.abs(level-voice.level)>.00001){voice.envelope.gain.setTargetAtTime(level,this.context.currentTime,.035);voice.level=level;}
        if(voice.pitch!==pitch){voice.source.playbackRate.setTargetAtTime(pitch,this.context.currentTime,.06);voice.pitch=pitch;}
      };
      adjust(idle,.27,1);
      if(state.horn){const horn=this.vehicleVoices.get('motorHorn')||this.startVehicleVoice('motorHorn');adjust(horn,.44,1);}
      else this.stopVehicleVoice('motorHorn');
      if(ratio<=.000001){this.stopVehicleVoice('motorDrive');return;}
      const drive=this.vehicleVoices.get('motorDrive')||this.startVehicleVoice('motorDrive');
      adjust(drive,.42*ratio,.85+.5*ratio);
    }
    update(x,dialogue=false,player=null,yaw=0){
      if(this.disposed)return;
      this.listener={x,z:player?.z||0,yaw};
      if(this.ready)for(const [id,voice] of this.doorVoices)this.positionDoorVoice(id,voice);
      const next=x>.6?'warehouse':x<-.6?'office':this.zone;
      if(next!==this.zone){this.zone=next;this.crossfade();this.notify();}
      if(this.ducked!==!!dialogue){this.ducked=!!dialogue;this.applyDucking();}
    }
    applyDucking(){
      if(!this.ready)return;
      const now=this.context.currentTime;
      const param=this.buses.music.gain;param.cancelScheduledValues(now);
      param.setTargetAtTime(.24*(this.ducked?.5:1),now,.28);
    }
    applyMute(){
      if(!this.ready)return;
      const now=this.context.currentTime;this.master.gain.cancelScheduledValues(now);
      this.master.gain.setTargetAtTime(this.muted?0:.9,now,.08);
    }
    toggle(){
      if(this.disposed)return;
      if(this.failed){this.failed=false;this.notify();void this.unlock();return;}
      this.muted=!this.muted;
      try{this.storage?.setItem('SCAI_AUDIO_MUTED',String(this.muted));}catch(e){}
      this.applyMute();this.notify();if(!this.muted)void this.unlock();
      this.syncVehicleAudio();
    }
    async suspend(){
      try{if(this.context?.state==='running')await this.context.suspend();}catch(e){}
    }
    async dispose(){
      this.disposed=true;
      for(const voice of this.effectSources){try{voice.source.stop();this.releaseEffectVoice(voice);}catch(e){}}
      this.doorVoices.clear();this.vehicleVoices.clear();this.vehicleState.running=false;this.effectSources.clear();this.doors={};this.effectBuffers=null;
      for(const source of this.sources){try{source.stop();source.disconnect();}catch(e){}}
      for(const node of this.nodes)node.disconnect();
      this.sources=[];this.nodes=[];this.layers=[];this.ready=false;
      const ctx=this.context;this.context=null;
      try{if(ctx&&ctx.state!=='closed')await ctx.close();}catch(e){}
    }
  }
  global.SCAIAudio={Soundscape};
})(window);
