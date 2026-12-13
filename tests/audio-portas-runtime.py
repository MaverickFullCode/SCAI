"""Efeitos sincronizados à física das portas: python tests/audio-portas-runtime.py."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json
ROOT=Path(__file__).resolve().parent.parent
HOOK="""window.requestAnimationFrame=()=>0;
Object.defineProperty(window,'SCAI3D',{configurable:true,set(api){const B=api.Engine;api.Engine=class extends B{constructor(...a){super(...a);window.qaEngine=this}};Object.defineProperty(window,'SCAI3D',{value:api})}});
Object.defineProperty(window,'SCAIAudio',{configurable:true,set(api){const B=api.Soundscape;api.Soundscape=class extends B{constructor(...a){super(...a);window.qaSound=this}};Object.defineProperty(window,'SCAIAudio',{value:api})}});"""
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',args=['--no-first-run'])
 try:
  for profile in ['computador','celular']:
   options={'viewport':{'width':1365,'height':864}}
   if profile=='celular':options.update(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,user_agent=pw.devices['iPhone 13']['user_agent'])
   context=browser.new_context(**options);page=context.new_page();page.add_init_script(HOOK);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   try:
    page.goto((ROOT/'SCAI.html').as_uri());page.locator('#heroPlay').click();f=page.frames[-1];f.locator('#startMission').click();f.wait_for_function('qaSound.ready&&qaSound.context.state==="running"',polling=30)
    f.evaluate('''()=>{window.advance=n=>{for(let i=0;i<n;i++){qaEngine.update(1/60);qaEngine.events.onFrame(qaEngine)}qaEngine.render()};
      qaSound.buses.music.disconnect();window.qaAnalyser=qaSound.context.createAnalyser();qaAnalyser.fftSize=1024;qaSound.buses.effects.connect(qaAnalyser);
      window.rms=()=>{const a=new Float32Array(1024);qaAnalyser.getFloatTimeDomainData(a);return Math.sqrt(a.reduce((s,x)=>s+x*x,0)/a.length)};
    }''')
    def silent():f.wait_for_function('qaSound.doorVoices.size===0&&qaSound.effectSources.size===0&&rms()<.0002',polling=20)
    def audible(id,key):
     assert f.evaluate(f'qaSound.doorVoices.get("{id}").source.buffer===qaSound.effectBuffers.{key}')
     f.wait_for_function('rms()>.001',polling=20)
    def use():
     if profile=='computador':page.keyboard.press('e')
     else:f.locator('#physicalBtn').tap()
     f.evaluate('advance(6)')
    for id,state,x,z,open_key,close_key,frames,inside,outside in [('glass','door',-1.1,0,'glassOpen','glassClose',90,.12,1.1),('shutter','shutter',15.9,3.07,'shutterOpen','shutterClose',190,16.6,18)]:
     f.evaluate(f'Object.assign(qaEngine.player,{{x:{x},z:{z},dir:Math.PI/2}});advance(6)');use();audible(id,open_key)
     f.evaluate(f'advance({frames})');assert f.evaluate(f'qaEngine.{state}.open')==1;silent()
     use();audible(id,close_key)
     f.evaluate(f'Object.assign(qaEngine.player,{{x:{inside},z:0}});advance({frames})');assert f.evaluate(f'qaEngine.{state}.blocked');silent()
     held=f.evaluate(f'qaEngine.{state}.open');f.evaluate('advance(30)');assert f.evaluate(f'qaEngine.{state}.open')==held
     f.evaluate(f'Object.assign(qaEngine.player,{{x:{outside},z:0}});advance(6)');audible(id,close_key);assert f.evaluate(f'qaSound.doorVoices.get("{id}").offset')>0
     f.evaluate(f'advance({frames})');assert f.evaluate(f'qaEngine.{state}.open')==0;silent()
    # Reverse an unfinished stroke; neither voice may remain after completion.
    f.evaluate('Object.assign(qaEngine.player,{x:-1.1,z:0});qaEngine.door.target=1;advance(12)');audible('glass','glassOpen')
    f.evaluate('qaEngine.door.target=0;advance(2)');audible('glass','glassClose');f.evaluate('advance(90)');silent()
    f.evaluate('Object.assign(qaEngine.player,{x:15.9,z:3.07});qaEngine.shutter.target=1;advance(6)');audible('shutter','shutterOpen')
    f.locator('#soundToggle').click() if profile=='computador' else f.locator('#soundToggle').tap();f.wait_for_function('qaSound.master.gain.value<.0001',polling=20)
    assert f.locator('#soundToggle').get_attribute('aria-pressed')=='false'
    f.evaluate('qaEngine.events.isBlocked=()=>true;advance(6)');silent();f.evaluate('qaEngine.events.isBlocked=()=>false;advance(6)');assert f.evaluate('qaSound.doorVoices.has("shutter")')
    f.evaluate('qaSound.dispose()');assert f.evaluate('qaSound.effectSources.size===0&&qaSound.context===null')
    assert not errors,errors;assert f.evaluate('qaEngine.gl.getError()')==0
    print(json.dumps({'profile':profile,'openingClosing':True,'pauseResume':True,'reverse':True,'nativeSignal':True,'muteAndDispose':True,'errors':errors}),flush=True)
   finally:context.close()
 finally:browser.close()
