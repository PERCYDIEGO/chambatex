import sys,os
from pathlib import Path
from playwright.sync_api import sync_playwright
ts=[float(x) for x in sys.argv[2:]] if sys.argv[1]=='m' else None
with sync_playwright() as p:
    b=p.chromium.launch();pg=b.new_page(viewport={'width':1080,'height':1920});pg.on('pageerror',lambda e:print('JS',e));pg.goto(Path('ep2.html').resolve().as_uri())
    if ts:
        for i,t in enumerate(ts):pg.evaluate('t=>go(t)',t);pg.screenshot(path=f'm2/{i:02d}.jpg',type='jpeg',quality=80)
    else:
        w,n,N=map(int,sys.argv[2:5])
        for f in range(w,N,n):pg.evaluate('t=>go(t)',f/30);pg.screenshot(path=f'f2/{f:05d}.jpg',type='jpeg',quality=93)
    b.close()
