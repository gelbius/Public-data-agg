import subprocess,numpy as np,sys
SR=44100
def load(n):
    r=subprocess.run(['ffmpeg','-v','error','-i',f'snd/{n}.mp3','-f','f32le','-ac','2','-ar',str(SR),'-'],capture_output=True).stdout; return np.frombuffer(r,'f4').reshape(-1,2)
db=lambda x:20*np.log10(max(1e-6,np.sqrt((x**2).mean())))
if __name__=='__main__':
    for n in ['music','drain','wave','surf','plink1','plink2','bloop1','bloop2']:
        a=load(n); m=a.mean(1); st=2.0 if n=='music' else (1 if len(a)>5*SR else .25); k=int(st*SR)
        S=np.abs(np.fft.rfft(m))**2; f=np.fft.rfftfreq(len(m),1/SR); c=(S*f).sum()/S.sum(); pk=np.abs(a).max(1); on=np.argmax(pk>.3*pk.max())/SR
        print(f'{n:7s} {len(a)/SR:.1f}s peak {pk.max():.2f} first loud {on:.2f}s at-peak {pk.argmax()/SR:.2f}s centroid {c:.0f}Hz domin {f[S.argmax()]:.0f}Hz | dB/{st}s',' '.join(f'{db(a[i:i+k]):.0f}' for i in range(0,len(a),k)))
