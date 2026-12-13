"""Buzina contínua por teclado e multitoque: python tests/audio-buzina-runtime.py."""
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
   opts={'viewport':{'width':1365,'height':864}}
   if profile=='celular':opts.update(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,user_agent=pw.devices['iPhone 13']['user_agent'])
   context=browser.new_context(**opts);page=context.new_page();page.add_init_script(HOOK);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   try:
    page.goto((ROOT/'SCAI.html').as_uri());page.locator('#heroPlay').click();f=page.frames[-1];f.locator('#startMission').click();f.wait_for_function('qaSound.ready',polling=30)
    f.evaluate('window.advance=n=>{for(let i=0;i<n;i++){qaEngine.update(1/60);qaEngine.events.onFrame(qaEngine)}qaEngine.render()};Object.assign(qaEngine.player,{x:11.945,z:-.3});advance(6)')
    if profile=='computador':page.keyboard.press('e')
    else:f.locator('#physicalBtn').tap()
    f.evaluate('advance(200)');assert f.evaluate('qaEngine.vehicleSeat.phase')=='driving';assert not f.locator('#runBtn').is_disabled();assert 'Buzinar' in f.locator('#runBtn').get_attribute('aria-label')
    session=context.new_cdp_session(page) if profile=='celular' else None
    if session:
     b=f.locator('#runBtn').bounding_box();c={'x':b['x']+b['width']/2,'y':b['y']+b['height']/2,'id':2}
     b=f.locator('#moveStick').bounding_box();t=f.locator('.stick-thumb').bounding_box();w={'x':b['x']+b['width']/2,'y':b['y']+t['height']/2+1,'id':1}
    def press():
     if session:session.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[c]})
     else:page.keyboard.down('c')
    def release():
     if session:session.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[c]})
     else:page.keyboard.up('c')
    def stopped():f.wait_for_function('!qaSound.vehicleVoices.has("motorHorn")&&![...qaSound.effectSources].some(v=>v.key==="motorHorn")',polling=20)
    press();assert f.evaluate('qaSound.vehicleVoices.has("motorHorn")')
    f.evaluate('''window.horn=qaSound.vehicleVoices.get('motorHorn');window.analyser=qaSound.context.createAnalyser();analyser.fftSize=2048;horn.envelope.connect(analyser);
      window.hornRms=()=>{const a=new Float32Array(2048);analyser.getFloatTimeDomainData(a);return Math.sqrt(a.reduce((s,x)=>s+x*x,0)/a.length)};
    ''')
    f.evaluate('window.holdUntil=qaSound.context.currentTime+1.3');f.wait_for_function('qaSound.context.currentTime>holdUntil&&hornRms()>.01',polling=30)
    assert f.evaluate('qaSound.vehicleVoices.get("motorHorn")===horn');release();assert not f.evaluate('qaSound.vehicleVoices.has("motorHorn")');stopped()
    # Hold C and forward together: driving keeps its normal maximum speed.
    f.evaluate('Object.assign(qaEngine.forklift,{x:40,z:-20,angle:0});advance(6)')
    if session:session.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[w,c]})
    else:page.keyboard.down('w');page.keyboard.down('c')
    f.evaluate('advance(180)');assert f.evaluate('qaEngine.forklift.speed')==10;assert f.evaluate('qaSound.vehicleVoices.has("motorHorn")');release();stopped()
    if session:session.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
    else:page.keyboard.up('w')
    press();f.evaluate("window.dispatchEvent(new Event('blur'))");assert not f.evaluate('qaEngine.keys.c');stopped()
    if session:session.send('Input.dispatchTouchEvent',{'type':'touchCancel','touchPoints':[]})
    else:page.keyboard.up('c')
    f.evaluate('advance(90)');press();page.keyboard.press('e');assert f.evaluate('qaEngine.vehicleSeat.phase')=='alighting';stopped();release()
    f.evaluate('advance(180)');assert f.evaluate('qaEngine.vehicleSeat') is None;assert 'Correr' in f.locator('#runBtn').get_attribute('aria-label')
    if session:session.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[w,c]})
    else:page.keyboard.down('w');page.keyboard.down('c')
    f.evaluate('advance(12)');assert f.evaluate('qaEngine.running');assert not f.evaluate('qaSound.vehicleVoices.has("motorHorn")')
    if session:session.send('Input.dispatchTouchEvent',{'type':'touchCancel','touchPoints':[]})
    else:page.keyboard.up('w');page.keyboard.up('c')
    f.evaluate('qaSound.dispose()');assert not errors,errors
    print(json.dumps({'profile':profile,'heldLoop':True,'releaseStopsSource':True,'drivingSpeedUnchanged':True,'blurAndExitStop':True,'footRunningPreserved':True,'errors':errors}),flush=True)
   finally:context.close()
 finally:browser.close()
