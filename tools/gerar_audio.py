"""Compõe músicas e efeitos de portas e motor do SCAI, sem downloads.

Requer Python, NumPy, SciPy e FFmpeg. Execute: python tools/gerar_audio.py
"""
from pathlib import Path
import base64, hashlib, json, shutil, subprocess, tempfile, sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'assets'/'audio'
SR=24000
TAU=2*np.pi
rng=np.random.default_rng(5271)

def noise(seconds,low=100,high=6000):
    n=round(seconds*SR)
    signal=rng.normal(size=n)
    return sosfilt(butter(2,[low,high],btype='bandpass',fs=SR,output='sos'),signal)

def add(track,wave,when,level=1,pan=0):
    wave=np.asarray(wave,dtype=np.float64)*level
    stereo=np.column_stack((wave*np.sqrt((1-pan)/2),wave*np.sqrt((1+pan)/2)))
    start=round(when*SR)%len(track);first=min(len(stereo),len(track)-start)
    track[start:start+first]+=stereo[:first]
    if first<len(stereo):track[:len(stereo)-first]+=stereo[first:]

def reverb(track,wet,decay):
    out=track.copy()
    for i,delay in enumerate([.029,.047,.073,.113,.179,.263,.389,.541,.733]):
        echo=np.roll(track,round(delay*SR),axis=0)
        if i%2:echo=echo[:,::-1]
        out+=echo*(wet*np.exp(-delay/decay))
    return out

def note(midi,seconds,kind='piano'):
    t=np.arange(round(seconds*SR))/SR;f=440*2**((midi-69)/12)
    if kind=='piano':
        wave=sum(np.sin(TAU*f*k*np.sqrt(1+.00008*k*k)*t+.08*k)*np.exp(-(1.15+.5*k)*t)/k**1.9 for k in range(1,8))
        wave+=noise(seconds,1200,6500)*np.exp(-t*100)*.025
        wave*=np.minimum(1,t/.006)
    elif kind=='mallet':
        wave=sum(a*np.sin(TAU*f*k*t)*np.exp(-d*t) for k,a,d in [(1,1,4.1),(2.76,.16,9),(5.4,.025,16)])
        wave*=np.minimum(1,t/.004)
    elif kind=='pad':
        wave=sum(np.sin(TAU*f*detune*t) for detune in [.9987,1,1.0013])/3
        wave+=.12*np.sin(TAU*f*2*t)
        wave*=np.sin(np.pi*np.minimum(1,t/seconds))**1.4
    else:
        wave=(np.sin(TAU*f*t)+.13*np.sin(TAU*f*2*t))*np.exp(-2.7*t)*np.minimum(1,t/.014)
    wave*=np.minimum(1,(seconds-t)/.04)
    return wave

def kick():
    t=np.arange(round(.26*SR))/SR
    return np.sin(TAU*(48*t+42*(1-np.exp(-25*t))/25))*np.exp(-t*22)*np.minimum(1,t/.002)

def click(seconds=.055,low=600,high=5500):
    t=np.arange(round(seconds*SR))/SR
    return noise(seconds,low,high)*np.exp(-t/(seconds/6))*np.minimum(1,t/.001)

def music(warehouse=False):
    bpm=100 if warehouse else 80;beat=60/bpm;bar=4*beat;duration=16*bar
    track=np.zeros((round(duration*SR),2))
    # Both scores share C major / A minor and an open pentatonic palette.
    # Crossing the doorway therefore keeps harmonies compatible.
    chords=[([60,64,67,69],36),([57,60,64,67],33),([57,62,64,69],38),([55,60,62,67],31)]
    motifs=[[72,76,74,67,69,72],[69,72,76,79,76,72],[74,76,69,72,69,64],[67,74,72,69,67,64]]
    for b in range(16):
        chord,bass=chords[(b//2)%4];start=b*bar
        for j,pitch in enumerate(chord):
            add(track,note(pitch,bar*1.8,'pad'),start-.2,.035 if warehouse else .048,(j-1.5)*.32)
        if warehouse:
            for step in [0,1.5,2,3.5]:add(track,note(bass,beat*.85,'bass'),start+step*beat,.18)
            for step in [0,2]:add(track,kick(),start+step*beat,.24)
            for step in [1,3]:add(track,click(.13,500,4500),start+step*beat,.13,-.1)
            for step in range(8):add(track,click(.06,3600,9000),start+step*beat/2,.035 if step%2 else .047,.35)
            pattern=[0,.75,1.5,2.5,3,3.5]
        else:
            for step in [0,2.5]:add(track,note(bass,beat*1.5,'bass'),start+step*beat,.085)
            for step in [1,3]:add(track,click(.07,2400,7000),start+step*beat,.012,-.3)
            pattern=[0,1,1.75,2.75,3.5] if b%2==0 else [.5,2,3]
        phrase=motifs[(b//2)%4]
        for j,step in enumerate(pattern):
            pitch=phrase[(j+(b%2)*2)%len(phrase)]
            add(track,note(pitch,1.25 if warehouse else 2.4,'mallet' if warehouse else 'piano'),start+step*beat,.11 if warehouse else .14,-.3+.12*j)
        if b%4==3:
            add(track,note(81,bar,'pad'),start,.016,.65)
    return reverb(track,.12 if warehouse else .16,.45 if warehouse else .65),duration,bpm

def door_sound(metal=False,opening=True):
    duration=1.8 if metal else 1.2;n=round(duration*SR);t=np.arange(n)/SR
    track=np.zeros((n,2));frequencies=np.fft.rfftfreq(n,1/SR)
    shape=1/(1+(frequencies/(1900 if metal else 2600))**8)
    shape*=1/(1+(90/np.maximum(1,frequencies))**6)
    spectrum=(rng.normal(size=len(shape))+1j*rng.normal(size=len(shape)))*shape;spectrum[0]=0
    bed=np.fft.irfft(spectrum,n);bed/=np.std(bed)
    frequency=round((58 if metal else 90 if opening else 80)*duration)/duration
    motor=(np.sin(TAU*frequency*t)+.24*np.sin(TAU*frequency*2*t)+.06*np.sin(TAU*frequency*4*t))
    add(track,motor*(.09 if metal else .055)+bed*(.055 if metal else .035),0)
    if metal:
        # Muted rolling slats: short rounded impacts, without a shrill squeal.
        count=18 if opening else 22
        for i in range(count):
            u=np.arange(round(.13*SR))/SR;env=np.minimum(1,u/.006)*np.exp(-u*38)
            ring=sum(a*np.sin(TAU*f*u) for f,a in [(143,.7),(281,.4),(487,.16),(823,.04)])
            impact=(ring+noise(.13,180,2800)*.28)*env
            add(track,impact,i*duration/count+rng.uniform(-.007,.007),rng.uniform(.10,.16),rng.uniform(-.12,.12))
    else:
        add(track,bed*(.006+.006*np.sin(TAU*t/duration*2)),0,1,.16)
    return reverb(track,.045,.16),duration

def engine_sound(accelerating=False):
    duration=2;n=round(duration*SR);t=np.arange(n)/SR;track=np.zeros((n,2))
    frequency=44 if accelerating else 28
    # A rounded combustion pulse and low resonances keep the motor present
    # without a piercing whine. All modulation closes exactly over the loop.
    phase=TAU*frequency*t+.045*np.sin(TAU*2*t)
    motor=sum(a*np.sin(k*phase+.11*k) for k,a in [(1,1),(2,.5),(3,.32),(4,.23),(6,.12),(8,.045)])
    pulse=.85+.15*np.sin(TAU*(8 if accelerating else 6)*t)
    f=np.fft.rfftfreq(n,1/SR);shape=1/(1+(f/(1700 if accelerating else 900))**8)
    shape*=1/(1+(80/np.maximum(1,f))**6)
    spectrum=(rng.normal(size=len(f))+1j*rng.normal(size=len(f)))*shape;spectrum[0]=0
    air=np.fft.irfft(spectrum,n);air/=np.std(air)
    add(track,motor*pulse*.08+air*(.022 if accelerating else .01),0)
    return reverb(track,.025,.12),duration

def horn_sound():
    duration=1;t=np.arange(SR)/SR;track=np.zeros((SR,2))
    tone=sum(a*np.sin(TAU*f*k*t+.05*k) for f in [440,554] for k,a in [(1,.5),(2,.085),(3,.025),(4,.008)])
    add(track,tone,0);return track,duration

def render(name,track,duration,kind,bpm=None):
    track-=np.mean(track,axis=0)
    track=np.tanh(track*1.15)
    rms=float(np.sqrt(np.mean(track**2)));target=.115 if kind=='music' else .12
    track*=min(target/rms,(.78 if kind=='music' else .66)/np.max(np.abs(track)))
    peak=float(np.max(np.abs(track)));rms=float(np.sqrt(np.mean(track**2)))
    with tempfile.TemporaryDirectory(prefix='scai-audio-') as temp:
        wav=Path(temp)/'loop.wav';wavfile.write(wav,SR,(track*32767).astype(np.int16))
        subprocess.run([shutil.which('ffmpeg'),'-y','-hide_banner','-loglevel','error','-i',str(wav),'-c:a','libmp3lame','-b:a','96k','-ar',str(SR),'-write_xing','1','-map_metadata','-1',str(OUT/(name+'.mp3'))],check=True)
    data=(OUT/(name+'.mp3')).read_bytes()
    return {'file':name+'.mp3','duration':duration,'sampleRate':SR,'kind':kind,'bpm':bpm,'peak':round(peak,5),'rms':round(rms,5),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'data':base64.b64encode(data).decode('ascii')}

def main():
    if not shutil.which('ffmpeg'):raise SystemExit('FFmpeg não encontrado no PATH.')
    OUT.mkdir(parents=True,exist_ok=True);tracks={}
    motor_only='--motor-only' in sys.argv;doors_only='--doors-only' in sys.argv;horn_only='--horn-only' in sys.argv
    if doors_only or motor_only or horn_only:
        source=(OUT/'faixas.js').read_text(encoding='utf-8')
        tracks={k:v for k,v in json.loads(source.split('window.SCAIAudioTracks=',1)[1].rsplit(';',1)[0]).items() if motor_only or horn_only or k not in ['glassOpen','glassClose','shutterOpen','shutterClose']}
    else:
        for zone,warehouse in [('escritorio',False),('galpao',True)]:
            wave,duration,bpm=music(warehouse);tracks[zone+'Music']=render(zone+'-musica',wave,duration,'music',bpm)
            print(f'{zone}: música {duration:g}s / {bpm} BPM',flush=True)
    if not motor_only and not horn_only:
        for key,name,metal,opening in [('glassOpen','vidro-abrir',False,True),('glassClose','vidro-fechar',False,False),('shutterOpen','metal-subir',True,True),('shutterClose','metal-descer',True,False)]:
            wave,duration=door_sound(metal,opening);tracks[key]=render(name,wave,duration,'effect')
            print(f'{name}: loop de movimento {duration:g}s',flush=True)
    if not doors_only and not horn_only:
        for key,name,accelerating in [('motorIdle','motor-marcha-lenta',False),('motorDrive','motor-aceleracao',True)]:
            wave,duration=engine_sound(accelerating);tracks[key]=render(name,wave,duration,'effect')
            print(f'{name}: loop de {duration:g}s',flush=True)
    if not doors_only and not motor_only:
        wave,duration=horn_sound();tracks['motorHorn']=render('motor-buzina',wave,duration,'effect')
        print('motor-buzina: loop contínuo enquanto C está pressionado',flush=True)
    (OUT/'faixas.js').write_text('/* Loops originais SCAI. Gerados por tools/gerar_audio.py; incorporação para execução offline. */\nwindow.SCAIAudioTracks='+json.dumps(tracks,ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf-8')
    (OUT/'manifesto.json').write_text(json.dumps({k:{key:value for key,value in v.items() if key!='data'} for k,v in tracks.items()},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('MP3 e pacote offline gerados em assets/audio.',flush=True)

if __name__=='__main__':main()
