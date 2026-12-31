# lay score + effects against the picture (times in seconds match film.py), write soundtrack.wav
import numpy as np, wave as W_, sys
from aud import load,SR
from scipy.signal import resample_poly,fftconvolve,butter,sosfilt
from fractions import Fraction
DUR=1296/24; N=int(DUR*SR); mix=np.zeros((N,2)); START={'1':0,'2':86/24,'3':316/24,'4':450/24,'5':608/24,'6':766/24,'7':882/24}
at=lambda s,t,n: START[s]+t*(n-1)/24          # scene, fraction, frames -> seconds
STEM=[]
def put(a,t,g): i=int(t*SR); a=a[:max(0,N-i)]; mix[i:i+len(a)]+=a*g; z=np.zeros((N,2)); z[i:i+len(a)]=a*g; STEM.append((t,z))
def norm(a,pk): return a/np.abs(a).max()*pk
def env(a,i,o): n=len(a); e=np.minimum(1,np.arange(n)/max(1,i*SR))*np.minimum(1,(n-np.arange(n))/max(1,o*SR)); return a*e[:,None]
def pitch(a,r): f=Fraction(1/r).limit_denominator(60); return resample_poly(a,f.numerator,f.denominator,axis=0)
rng=np.random.default_rng(2); L=int(3.2*SR); ir=rng.normal(size=(L,2))*np.exp(-np.arange(L)/SR*2.0)[:,None]; ir=sosfilt(butter(2,[250,5000],'band',fs=SR,output='sos'),ir,axis=0); ir/=np.sqrt((ir**2).sum(0))
def verb(a,w): a=np.vstack([a,np.zeros((L,2))]); return a+w*np.stack([fftconvolve(a[:,c],ir[:,c])[:len(a)] for c in(0,1)],1)
mus=load('music')
# the score is 42 s and the film 54 s: replay the 14.6 s before 20.3 s, where the harmony and loudness match, with a soft crossfade
A,G,XF=int(20.3*SR),int(14.6*SR),int(1.2*SR); k=np.linspace(0,np.pi/2,XF)[:,None]; mus=np.vstack([mus[:A],mus[A:A+XF]*np.cos(k)+mus[A-G:A-G+XF]*np.sin(k),mus[A-G+XF:]])
pl=load('plink2')[int(.50*SR):]; P0=891.
put(env(norm(mus,1.)[:N],.6,2.2),0,.62)
put(env(norm(load('surf'),1.),.8,3),0,.22)
put(env(norm(load('drain'),1.),.8,2.0),at('2',.08,240),.36)
wv=norm(load('wave'),1.); put(env(wv,.6,2),at('7',214/377,378),.27)   # the sea returns
# every drop keeps its own note (D# and A#, the score's home key): the smaller the drop, the higher the note
N_={'all':311.1,'fresh':466.2,'lakes':622.3,'vapor':932.3,'dot':1244.5}
ev=[(at('2',.965,240),'all',.60,.5),(at('4',.47,168),'fresh',.56,.6),(at('5',.41,168),'lakes',.50,.7),(at('6',46/125,126),'vapor',.56,.8),
    (at('7',54/377,378),'fresh',.50,.6),(at('7',150/377,378),'all',.60,.5),(at('7',313/377,378),'dot',.40,1.1)]   # the bigger drops come into view again; then the dot
for t,nm,g,w in ev:
    f=N_[nm]
    put(verb(norm(pitch(pl,f/P0),1.),w),t-.07*P0/f,g)  # lowering the pitch stretches the lead-in, so start earlier
    print(f'plink {t:.2f}s {nm} {f:.0f} Hz')
b=norm(load('bloop1'),1.)[int(.45*SR):]; put(env(pitch(b,.7),.02,.5),at('4',.20,168),.27); put(env(pitch(norm(load('bloop2'),1.)[int(.45*SR):],1.25),.02,.4),at('5',.20,168),.25)
put(env(pitch(norm(load('surf'),1.)[int(1*SR):int(4*SR)],1.5),.7,1.0),at('7',240/377,378),.16)   # a breath of air as the vapor goes back up
for t,z in STEM[1:]:
    e=np.convolve((z**2).mean(1),np.ones(SR//5)/(SR//5),'same'); i=int(e.argmax()); q=slice(max(0,i-SR//10),i+SR//10); print(f'effect at {t:.1f}s: {10*np.log10((z[q]**2).mean()/(STEM[0][1][q]**2).mean()):+.0f} dB against score')
mix=env(mix,.05,1.2); mix=np.tanh(mix*1.05)
out=(mix.clip(-1,1)*32767).astype('<i2'); w=W_.open('snd/raw.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes()); w.close()
print('dB per 2s',' '.join(f'{20*np.log10(np.sqrt((mix[i:i+2*SR]**2).mean())+1e-6):.0f}' for i in range(0,N,2*SR)))
