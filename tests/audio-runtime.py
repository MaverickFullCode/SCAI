"""Áudio real no Edge, por arquivo local e HTTP: python tests/audio-runtime.py."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
import json,tempfile,sys
ROOT=Path(__file__).resolve().parent.parent
HOOK="""window.requestAnimationFrame=()=>0;
Object.defineProperty(window,'SCAI3D',{configurable:true,set(api){const Base=api.Engine;api.Engine=class extends Base{constructor(...a){super(...a);window.qaEngine=this}};Object.defineProperty(window,'SCAI3D',{value:api})}});
Object.defineProperty(window,'SCAIAudio',{configurable:true,set(api){const Base=api.Soundscape;api.Soundscape=class extends Base{constructor(...a){super(...a);window.qaSound=this}dispose(){const result=super.dispose();parent.postMessage({type:'qa:audio-closed',disposed:this.disposed,sources:this.sources.length},'*');return result}};Object.defineProperty(window,'SCAIAudio',{value:api})}});
window.qaAudioClosed=[];addEventListener('message',e=>{if(e.data?.type==='qa:audio-closed')qaAudioClosed.push(e.data)});"""
class Handler(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT)))
Thread(target=server.serve_forever,daemon=True).start()
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(headless=True,executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',args=['--no-first-run'])
  try:
   for profile,width,height,http in [('computador',1365,864,False),('celular',320,740,False),('tablet',1024,768,True)]:
    if sys.argv[1:] and profile not in sys.argv[1:]:continue
    opts={'viewport':{'width':width,'height':height}}
    if profile!='computador':opts.update(is_mobile=True,has_touch=True,user_agent=pw.devices['iPad (gen 7)' if profile=='tablet' else 'iPhone 13']['user_agent'])
    context=browser.new_context(**opts);page=context.new_page();page.add_init_script(HOOK);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
     page.goto(f'http://127.0.0.1:{server.server_port}/SCAI.html' if http else (ROOT/'SCAI.html').as_uri());page.locator('#heroPlay').click();f=page.frames[-1]
     f.locator('#startMission').wait_for();assert f.evaluate('qaSound.context===null'),'áudio deve aguardar um gesto do jogador'
     f.locator('#startMission').click();f.wait_for_function('qaSound.ready&&qaSound.context.state==="running"',polling=50)
     f.evaluate('''async()=>{await SCAIGraphics.ready;window.advance=n=>{for(let i=0;i<n;i++){qaEngine.update(1/60);qaEngine.events.onFrame(qaEngine)}qaEngine.render()};advance(6);
       window.qaAnalyser=qaSound.context.createAnalyser();qaAnalyser.fftSize=2048;qaSound.master.connect(qaAnalyser);
       window.rms=()=>{const a=new Float32Array(qaAnalyser.fftSize);qaAnalyser.getFloatTimeDomainData(a);return Math.sqrt(a.reduce((s,x)=>s+x*x,0)/a.length)};
       window.qaEnded=0;qaSound.sources.forEach(s=>s.onended=()=>qaEnded++);
     }''')
     f.wait_for_function('rms()>.001',polling=50)
     assert f.evaluate('qaSound.sources.length')==2
     assert f.evaluate('qaSound.sources.every(s=>s.loop&&s.loopEnd>30&&s.buffer.numberOfChannels===2)')
     assert f.evaluate('qaSound.zone')=='office'
     brand=f.locator('.brand').bounding_box();right=f.locator('.rightTop').bounding_box();assert brand['x']+brand['width']<=right['x'];assert right['x']+right['width']<=width+.5
     assert f.evaluate('''()=>{const r=document.createRange();r.selectNodeContents(document.querySelector('#quality'));return r.getClientRects().length===1}'''),'botão Eco deve caber em uma linha'
     if profile=='computador':
      # A fast playback clock exercises every native loop without waiting 48 s.
      f.evaluate('qaSound.sources.forEach(s=>s.playbackRate.value=16);qaEngine.door.open=qaEngine.door.target=1;Object.assign(qaEngine.player,{x:-1.2,z:0});qaEngine.yaw=-Math.PI/2;qaEngine.keys.w=true;advance(50);qaEngine.keys={};advance(6)')
      assert f.evaluate('qaSound.zone')=='warehouse'
      f.wait_for_function('qaSound.context.currentTime>qaSound.transition.end+.15',polling=50)
      assert f.evaluate('qaSound.layers.filter(l=>l.zone==="office").every(l=>l.gain.gain.value<.001)')
      assert f.evaluate('qaSound.layers.filter(l=>l.zone==="warehouse").every(l=>l.gain.gain.value>.999)')
      f.wait_for_function('qaSound.context.currentTime>4.3&&rms()>.001',polling=50);assert f.evaluate('qaEnded')==0
      f.evaluate('qaSound.sources.forEach(s=>s.playbackRate.value=1);Object.assign(qaEngine.player,{x:-2,z:0});advance(6)')
      assert f.evaluate('qaSound.zone')=='office'
      f.wait_for_function('qaSound.blendAt(qaSound.context.currentTime)<.7',polling=50)
      delta=f.evaluate('''()=>{const before=qaSound.layers.map(l=>l.gain.gain.value);Object.assign(qaEngine.player,{x:2,z:0});advance(6);return Math.max(...qaSound.layers.map((l,i)=>Math.abs(l.gain.gain.value-before[i])))}''');assert delta<.03
      f.evaluate('qaSound.update(2,true)');f.wait_for_function('qaSound.buses.music.gain.value<.15',polling=50)
     else:
      f.evaluate('Object.assign(qaEngine.player,{x:45,z:-20});advance(6)');assert f.evaluate('qaSound.zone')=='warehouse'
      assert f.evaluate('qaSound.sources.length')==2
     if profile=='celular':f.locator('#scene').screenshot(path=str(Path(tempfile.gettempdir())/'scai-audio-celular.png'))
     f.locator('#soundToggle').click() if profile=='computador' else f.locator('#soundToggle').tap()
     assert f.locator('#soundToggle').get_attribute('aria-pressed')=='false'
     muted_right=f.locator('.rightTop').bounding_box();assert muted_right['x']>=brand['x']+brand['width'] and muted_right['x']+muted_right['width']<=width+.5
     f.wait_for_function('qaSound.master.gain.value<.0001&&rms()<.0002',polling=50)
     # Reload retains mute, with no decoding until sound is requested again.
     f.goto(f.url);f.locator('#startMission').click();assert f.evaluate('qaSound.muted&&qaSound.context===null')
     f.locator('#soundToggle').click() if profile=='computador' else f.locator('#soundToggle').tap()
     f.wait_for_function('qaSound.ready&&qaSound.context.state==="running"',polling=50)
     await_closed=page.evaluate('qaAudioClosed.length');page.locator('#closeGame').click()
     page.wait_for_function(f'qaAudioClosed.length>{await_closed}',polling=50)
     assert page.evaluate('qaAudioClosed.at(-1).disposed&&qaAudioClosed.at(-1).sources===0')
     assert not errors,errors
     print(json.dumps({'profile':profile,'http':http,'nativeAudio':True,'twoMusicLoops':True,'smoothTransition':True,'muteSaved':True,'closedOnExit':True,'errors':errors}),flush=True)
    finally:context.close()
  finally:browser.close()
finally:server.shutdown();server.server_close()
