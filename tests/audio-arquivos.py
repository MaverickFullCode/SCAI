"""Confere os MP3 e a versão incorporada, sem reproduzir o áudio."""
from pathlib import Path
import base64,hashlib,json,subprocess
import numpy as np
ROOT=Path(__file__).resolve().parent.parent
source=(ROOT/'assets/audio/faixas.js').read_text(encoding='utf-8')
tracks=json.loads(source.split('window.SCAIAudioTracks=',1)[1].rsplit(';',1)[0])
assert set(tracks)=={'escritorioMusic','galpaoMusic','glassOpen','glassClose','shutterOpen','shutterClose','motorIdle','motorDrive','motorHorn'}
assert not list((ROOT/'assets/audio').glob('*-ambiente.mp3'))
for key,track in tracks.items():
 path=ROOT/'assets/audio'/track['file'];data=path.read_bytes()
 assert base64.b64decode(track['data'])==data
 assert hashlib.sha256(data).hexdigest()==track['sha256']
 decoded=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-i',str(path),'-f','f32le','-ar','24000','-ac','2','-'],check=True,stdout=subprocess.PIPE).stdout
 wave=np.frombuffer(decoded,dtype='<f4').reshape(-1,2)
 duration=len(wave)/24000;rms=float(np.sqrt(np.mean(wave**2)));peak=float(np.max(np.abs(wave)))
 assert abs(duration-track['duration'])<.002,(key,duration)
 assert np.isfinite(wave).all() and .025<rms<.2 and peak<.99,(key,rms,peak)
 # At the seam, neither a silence nor a discontinuity exceeding ordinary local transients.
 join=float(np.max(np.abs(wave[0]-wave[-1])));edges=np.concatenate((wave[-2400:],wave[:2400]))
 typical=float(np.quantile(np.max(np.abs(np.diff(edges,axis=0)),axis=1),.99))
 assert join<max(.03,typical*2),(key,join,typical)
 assert np.sqrt(np.mean(wave[:2400]**2))>.005 and np.sqrt(np.mean(wave[-2400:]**2))>.005
 print(json.dumps({'track':key,'duration':duration,'rms':round(rms,4),'peak':round(peak,4),'seam':round(join,5),'bytes':len(data)}),flush=True)
