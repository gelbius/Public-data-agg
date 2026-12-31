# lay score + effects against the picture (times in seconds match film.py), write soundtrack.wav
import numpy as np, wave as W_, sys
from aud import load,SR
from scipy.signal import resample_poly,fftconvolve,butter,sosfilt
from fractions import Fraction
DUR=1104/24; N=int(DUR*SR); mix=np.zeros((N,2)); START={'1':0,'2':86/24,'3':316/24,'4':450/24,'5':608/24,'6':766/24,'7':900/24}
at=lambda s,t,n: START[s]+t*(n-1)/24          # scene, fraction, frames -> seconds
STEM=[]
def put(a,t,g): i=int(t*SR); a=a[:max(0,N-i)]; mix[i:i+len(a)]+=a*g; z=np.zeros((N,2)); z[i:i+len(a)]=a*g; STEM.append((t,z))
def norm(a,pk): return a/np.abs(a).max()*pk
def env(a,i,o): n=len(a); e=np.minimum(1,np.arange(n)/max(1,i*SR))*np.minimum(1,(n-np.arange(n))/max(1,o*SR)); return a*e[:,None]
def pitch(a,r): f=Fraction(1/r).limit_denominator(60); return resample_poly(a,f.numerator,f.denominator,axis=0)
rng=np.random.default_rng(2); L=int(3.2*SR); ir=rng.normal(size=(L,2))*np.exp(-np.arange(L)/SR*2.0)[:,None]; ir=sosfilt(butter(2,[250,5000],'band',fs=SR,output='sos'),ir,axis=0); ir/=np.sqrt((ir**2).sum(0))
def verb(a,w): a=np.vstack([a,np.zeros((L,2))]); return a+w*np.stack([fftconvolve(a[:,c],ir[:,c])[:len(a)] for c in(0,1)],1)
mus=load('music')
# the score is 42 s and the film 46 s: replay the 5.58 s before 27.5 s, where the harmony and loudness match, with a soft crossfade
A,G,XF=int(27.5*SR),int(134/24*SR),int(1.2*SR); k=np.linspace(0,np.pi/2,XF)[:,None]; mus=np.vstack([mus[:A],mus[A:A+XF]*np.cos(k)+mus[A-G:A-G+XF]*np.sin(k),mus[A-G+XF:]])
def note(t,lo,hi):   # strongest score pitch around time t, folded into a target octave
    m=mus.mean(1)[int(max(0,t-1.5)*SR):int((t+1.5)*SR)]; S=np.abs(np.fft.rfft(m*np.hanning(len(m)),SR*4)); f=np.fft.rfftfreq(SR*4,1/SR); ch=np.zeros(12)
    for k in range(12):
        for o in range(5): 
            f0=65.406*2**(o+k/12); ch[k]+=S[(f>f0*.985)&(f<f0*1.015)].max()
    f0=65.406*2**(ch.argmax()/12)
    while f0<lo: f0*=2
    return f0, ch.argmax()
pl=load('plink2')[int(.50*SR):]; P0=891.
put(env(norm(mus,1.)[:N],.6,2.2),0,.62)
put(env(norm(load('surf'),1.),.8,3),0,.22)
put(env(norm(load('drain'),1.),.8,2.0),at('2',.08,240),.36)
wv=norm(load('wave'),1.); put(env(wv,.6,2),at('7',.04,168)-.6,.34)
ev=[(at('2',.965,240),200,.60,.5),(at('4',.47,168),400,.56,.6),(at('5',.41,168),560,.50,.7),(at('6',.32,144),932,.56,.8),(at('7',.625,168),1000,.46,1.1)]
for t,lo,g,w in ev:
    f,k=note(t,lo,0) if lo!=932 else (932.3,10)   # vapor: A#, the step between its neighbours
    put(verb(norm(pitch(pl,f/P0),1.),w),t-.07*P0/f,g)  # lowering the pitch stretches the lead-in, so start earlier
    print(f'plink {t:.2f}s at {f:.0f} Hz','C C# D D# E F F# G G# A A# B'.split()[k])
b=norm(load('bloop1'),1.)[int(.45*SR):]; put(env(pitch(b,.7),.02,.5),at('4',.20,168),.27); put(env(pitch(norm(load('bloop2'),1.)[int(.45*SR):],1.25),.02,.4),at('5',.20,168),.25)
put(env(pitch(norm(load('surf'),1.)[int(1*SR):int(4*SR)],1.5),.7,1.0),at('6',.80,144),.16)   # a breath of air as the vapor goes back up
for t,z in STEM[1:]:
    e=np.convolve((z**2).mean(1),np.ones(SR//5)/(SR//5),'same'); i=int(e.argmax()); q=slice(max(0,i-SR//10),i+SR//10); print(f'effect at {t:.1f}s: {10*np.log10((z[q]**2).mean()/(STEM[0][1][q]**2).mean()):+.0f} dB against score')
mix=env(mix,.05,1.2); mix=np.tanh(mix*1.05)
out=(mix.clip(-1,1)*32767).astype('<i2'); w=W_.open('snd/raw.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes()); w.close()
print('dB per 2s',' '.join(f'{20*np.log10(np.sqrt((mix[i:i+2*SR]**2).mean())+1e-6):.0f}' for i in range(0,N,2*SR)))
