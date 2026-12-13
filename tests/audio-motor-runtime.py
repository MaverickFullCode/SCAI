"""Motor com áudio nativo e fontes verificadas: python tests/audio-motor-runtime.py."""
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
    page.goto((ROOT/'SCAI.html').as_uri());page.locator('#heroPlay').click();f=page.frames[-1];f.locator('#startMission').click();f.wait_for_function('qaSound.ready',polling=30)
    f.evaluate('''()=>{window.advance=n=>{for(let i=0;i<n;i++){qaEngine.update(1/60);qaEngine.events.onFrame(qaEngine)}qaEngine.render()};
      qaSound.buses.music.disconnect();window.qaAnalyser=qaSound.context.createAnalyser();qaAnalyser.fftSize=4096;qaSound.buses.effects.connect(qaAnalyser);
      window.rms=()=>{const a=new Float32Array(4096);qaAnalyser.getFloatTimeDomainData(a);return Math.sqrt(a.reduce((s,x)=>s+x*x,0)/a.length)};
      Object.assign(qaEngine.player,{x:11.945,z:-.3});advance(6);
    }''')
    def use():
     if profile=='computador':page.keyboard.press('e')
     else:f.locator('#physicalBtn').tap()
    def audible():f.wait_for_function('rms()>.002',polling=30)
    def silent():f.wait_for_function('qaSound.vehicleVoices.size===0&&qaSound.effectSources.size===0&&rms()<.0002',polling=30)
    session=context.new_cdp_session(page) if profile=='celular' else None
    def drive(reverse=False):
     if profile=='computador':page.keyboard.down('s' if reverse else 'w')
     else:
      b=f.locator('#moveStick').bounding_box();thumb=f.locator('.stick-thumb').bounding_box();r=(b['width']-thumb['width'])/2-1
      session.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':b['x']+b['width']/2,'y':b['y']+b['height']/2+(r if reverse else -r),'id':1}]})
    def release():
     if profile=='computador':page.keyboard.up('w');page.keyboard.up('s')
     else:session.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
    assert f.evaluate('qaSound.vehicleVoices.size')==0;use()
    f.evaluate('while(qaEngine.vehicleSeat.phase==="approaching")advance(1);advance(90)');assert f.evaluate('qaEngine.vehicleSeat.phase')=='boarding';assert f.evaluate('qaSound.vehicleVoices.size')==0
    f.evaluate('''let guard=0;while(qaEngine.vehicleSeat.phase==='boarding'&&guard++<100){if(qaSound.vehicleVoices.size)throw new Error('motor antes de sentar');advance(1)}''')
    assert f.evaluate('qaEngine.vehicleSeat.phase')=='driving';assert f.evaluate('qaSound.vehicleVoices.size===1&&qaSound.vehicleVoices.has("motorIdle")')
    audible();f.wait_for_function('qaSound.vehicleVoices.get("motorIdle").envelope.gain.value>.269',polling=30);idle_rms=f.evaluate('rms()')
    f.evaluate('window.initialIdle=qaSound.vehicleVoices.get("motorIdle");Object.assign(qaEngine.forklift,{x:40,z:-20,angle:0});advance(6)');drive();f.evaluate('advance(30)')
    low=f.evaluate('qaSound.vehicleVoices.get("motorDrive").level');assert 0<low<.2
    f.evaluate('window.initialDrive=qaSound.vehicleVoices.get("motorDrive");advance(120)');assert f.evaluate('qaEngine.forklift.speed')==10
    assert f.evaluate('qaSound.vehicleVoices.get("motorDrive").level')==.42
    assert f.evaluate('qaSound.vehicleVoices.get("motorIdle")===initialIdle&&qaSound.vehicleVoices.get("motorDrive")===initialDrive')
    f.wait_for_function('qaSound.vehicleVoices.get("motorDrive").envelope.gain.value>.419',polling=30);audible();assert f.evaluate('rms()')>idle_rms*1.3
    release();f.evaluate('advance(60)');assert f.evaluate('qaEngine.forklift.speed')==0
    f.wait_for_function('qaSound.vehicleVoices.size===1&&qaSound.effectSources.size===1',polling=30);assert f.evaluate('qaSound.vehicleVoices.has("motorIdle")&&!qaSound.effectSources.has(initialDrive)')
    drive(True);f.evaluate('advance(120)');assert f.evaluate('qaEngine.forklift.speed')==-5.2;assert f.evaluate('qaSound.vehicleVoices.get("motorDrive").level')==.42;release()
    # Muting destroys the motor sources; unmuting restores only the current state.
    f.locator('#soundToggle').click() if profile=='computador' else f.locator('#soundToggle').tap();silent()
    f.locator('#soundToggle').click() if profile=='computador' else f.locator('#soundToggle').tap();audible();assert f.evaluate('qaSound.vehicleVoices.size')==2
    use();assert f.evaluate('qaEngine.vehicleSeat.phase')=='alighting';assert f.evaluate('qaSound.vehicleVoices.size')==0;silent()
    f.evaluate('advance(180)');assert f.evaluate('qaEngine.vehicleSeat') is None;assert f.evaluate('qaSound.effectSources.size')==0
    # A later entry creates one fresh idle source, without revving at rest.
    f.evaluate('Object.assign(qaEngine.player,SCAIForklift.point(qaEngine.forklift,SCAIForklift.seatX,1.05));advance(6)');use();f.evaluate('advance(200)');audible()
    assert f.evaluate('qaSound.vehicleVoices.size===1&&qaSound.vehicleVoices.get("motorIdle")!==initialIdle')
    f.evaluate('qaSound.dispose()');assert f.evaluate('qaSound.effectSources.size===0&&qaSound.vehicleVoices.size===0&&qaSound.context===null')
    assert not errors,errors;assert f.evaluate('qaEngine.gl.getError()')==0
    print(json.dumps({'profile':profile,'startsAfterBoarding':True,'speedControlsVolume':True,'reverse':True,'noSilentRevLoop':True,'stopsAtExitStart':True,'muteAndReentry':True,'errors':errors}),flush=True)
   finally:context.close()
 finally:browser.close()
