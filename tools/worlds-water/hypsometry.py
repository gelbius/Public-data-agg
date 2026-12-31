"""Share of ocean volume left at each sea level, so the drop grows as the sea drains. Writes tex/hyps.npy."""
import numpy as np
z=np.load('tex/bed.npy').astype('f8'); n=z.shape[0]; w=np.cos(np.radians(90-(np.arange(n)+.5)*180/n))[:,None]
L=np.linspace(0,-11000,111); V=np.array([(np.clip(l-z,0,None)*w).sum() for l in L]); np.save('tex/hyps.npy',np.stack([L,V/V[0]]))
