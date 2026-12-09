import wave, math, random, array, json, sys
SR=44100; DUR=120; N=SR*DUR
buf=array.array('f',[0.0])*N
def add(t0,dur,fn,amp):
    a=int(t0*SR); b=min(N,int((t0+dur)*SR))
    for i in range(a,b):
        buf[i]+=amp*fn((i-a)/SR)
# drone with swell
for i in range(N):
    t=i/SR
    sw=0.5+0.5*math.sin(2*math.pi*t/16)
    env=min(1,t/2)*min(1,(DUR-t)/3)
    bright=1 if t>22 else 0
    buf[i]+=env*(0.045*math.sin(2*math.pi*55*t)+0.03*math.sin(2*math.pi*82.41*t)*sw+bright*0.012*math.sin(2*math.pi*164.8*t)*(1-sw))
# heartbeat 0-22s
thump=lambda x: math.sin(2*math.pi*48*x)*math.exp(-x/0.09)
k=0.4
while k<21:
    add(k,0.5,thump,0.45); add(k+0.28,0.5,thump,0.3); k+=1.15
# whoosh into reveal at 22s
random.seed(7); lp=0.0
a=int(20.6*SR); b=int(22.4*SR)
for i in range(a,b):
    p=(i-a)/(b-a); lp+=(random.uniform(-1,1)-lp)*(0.02+0.25*p)
    buf[i]+=lp*0.35*(p**2)*(1 if p<0.92 else (1-p)/0.08)
# P0 flip alarm ping at 36.8s
add(36.8,1.6,lambda x:(math.sin(2*math.pi*880*x)+0.6*math.sin(2*math.pi*1320*x))*math.exp(-x/0.35),0.12)
add(37.15,1.6,lambda x:(math.sin(2*math.pi*880*x)+0.6*math.sin(2*math.pi*1320*x))*math.exp(-x/0.35),0.09)
# compliance cell ticks
for j in range(3):
    for r in range(7):
        add(68+1.0+(j*7+r)*0.2,0.08,lambda x:math.sin(2*math.pi*1600*x)*math.exp(-x/0.015),0.05)
# end chord
for f in (220,277.18,329.63,440):
    add(112.2,7.8,lambda x,f=f:math.sin(2*math.pi*f*x)*min(1,x/0.8)*math.exp(-x/4),0.045)
# voice-over
starts={'s1':0,'s2':10,'s3':22,'s4':30,'s5':55,'s6':68,'s7':85,'s8':100,'s9':112}
AT=0.6
vo={}
texts={l.split('\t')[0]:l.split('\t')[2] for l in open('vo.tsv').read().splitlines() if l}
for sid,st in starts.items():
    w=wave.open(f'vo/{sid}.wav'); n=w.getnframes(); data=array.array('h',w.readframes(n))
    a=int((st+AT)*SR)
    for i,v in enumerate(data):
        if a+i<N: buf[a+i]+=0.95*v/32768
    shown=texts[sid].replace('quatre point huit point deux','4.8.2').replace('P zéro','P0')  # subtitles show what the voice spells out
    vo[sid]={'at':AT,'d':round(n/SR,2),'text':shown}
peak=max(abs(x) for x in buf); g=0.95/peak if peak>0.95 else 1
out=array.array('h',(int(max(-1,min(1,x*g))*32767) for x in buf))
w=wave.open('mix.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes()); w.close()
json.dump(vo,open('vo.json','w'),ensure_ascii=False)
print('mix ok peak',round(peak,2))
