from pathlib import Path
from playwright.sync_api import sync_playwright
B,BD,A,AD,S,SD,K,H='#2E3D8F','#222E70','#F0B34A','#CF8F2B','#C98A5E','#A96C45','#161B3A','#2A2220'
def limb(d,w,c,ol): 
    f='fill="none" stroke-linecap="round" stroke-linejoin="round"'
    return (f'<path d="{d}" {f} stroke="{K}" stroke-width="{w+2*ol}"/>' if ol else '')+f'<path d="{d}" {f} stroke="{c}" stroke-width="{w}"/>'
def st(ol): return f'stroke="{K}" stroke-width="{ol}" stroke-linejoin="round" stroke-linecap="round"' if ol else ''
def logo(x,y,r):
    k=r/16
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{B}"/><g transform="translate({x-16*k*1.02} {y-16*k*1.02}) scale({k*1.02})"><path d="M22.5 9.6A9 9 0 1 0 22.5 22.4" fill="none" stroke="#fff" stroke-width="4.6" stroke-linecap="round"/><path d="M22.5 9.6A9 9 0 1 0 22.5 22.4" fill="none" stroke="{B}" stroke-width="1" stroke-linecap="round" stroke-dasharray="1.5 1.7"/><path d="M20 23.6 27 16.6" stroke="{A}" stroke-width="2.6" stroke-linecap="round"/><circle cx="26" cy="17.6" r="1" fill="{B}"/></g>'
def shield(x,y,s,ol):
    return f'<g transform="translate({x} {y}) scale({s})"><path d="M0 82C-34 56-82 26-82-22C-82-62-30-76 0-42C30-76 82-62 82-22C82 26 34 56 0 82Z" fill="{A}" {st(ol/s if ol else 0)}/>{logo(0,-8,47)}</g>'
def hand(x,y,r,ol,extra=''): return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{S}" {st(ol)}/>'+extra
def head(x,y,s,ol,mood,rot=0):
    o=st(ol/s if ol else 0); ink=f'stroke="{K}" stroke-linecap="round" fill="none"'
    g=f'<g transform="translate({x} {y}) rotate({rot}) scale({s})">'
    for m in(-1,1):
        g+=limb(f'M{m*48} -140Q{m*62} -215 {m*112} -262',11,B,(ol/s if ol else 0)*.8)+f'<circle cx="{m*114}" cy="-266" r="21" fill="{A}" {o}/>'
    g+=f'<path d="M0-172C88-172 132-105 128-14C126 80 84 172 0 178C-84 172-126 80-128-14C-132-105-88-172 0-172Z" fill="{B}" {o}/>'
    for m in(-1,1): g+=f'<ellipse cx="{m*97}" cy="22" rx="20" ry="31" fill="{S}" {o}/>'
    # cara larga y chupada
    g+=f'<path d="M0-118C66-118 98-72 96-6C95 40 80 74 64 104C48 138 26 154 0 154C-26 154-48 138-64 104C-80 74-95 40-96-6C-98-72-66-118 0-118Z" fill="{S}" {o}/>'
    g+=f'<path d="M-68 62Q-54 86-58 108M68 62Q54 86 58 108" {ink} style="stroke:{SD}" stroke-width="7"/>'
    # mechones despeinados
    g+=f'<path d="M-88-56C-76-112-34-124 0-124C36-124 76-112 88-56C74-76 66-82 56-86L50-58L30-90L14-62L-4-92L-24-60L-36-90L-56-60L-60-84C-72-78-80-70-88-56Z" fill="{H}"/>'
    dy={'renegon':0,'susto':-14,'heroe':-6}[mood]
    for m in(-1,1):
        ry=27 if mood=='susto' else 21
        g+=f'<ellipse cx="{m*39}" cy="-10" rx="25" ry="{ry}" fill="#fff" {st(4)}/>'
        px=m*39+(0 if mood=='susto' else 5); g+=f'<circle cx="{px}" cy="-7" r="{7 if mood=="susto" else 10}" fill="{K}"/><circle cx="{px+3}" cy="-11" r="3" fill="#fff"/>'
        if mood!='susto': g+=f'<path d="M{m*39-27}-10A27 23 0 0 1 {m*39+27}-10Q{m*39}-19 {m*39-27}-10Z" fill="{SD}" {st(3)}/>'
        g+=f'<path d="M{m*39-21} 22Q{m*39} 35 {m*39+21} 20" {ink} style="stroke:{SD}" stroke-width="6"/>'
        a,b={'renegon':(-34,-50),'susto':(-60,-46),'heroe':(-42,-56)}[mood]
        g+=f'<path d="M{m*14} {a}Q{m*40} {b-12} {m*68} {b+8}" {ink} style="stroke:{H}" stroke-width="13"/>'
    g+=f'<path d="M-7-6C-10 20-27 34-20 47C-12 58 12 58 20 47C27 34 10 20 7-6" fill="{S}" stroke="{SD if not ol else K}" stroke-width="5" stroke-linecap="round"/>'
    if mood=='susto': g+=f'<ellipse cx="0" cy="108" rx="25" ry="26" fill="#5B1F24" {st(4)}/><path d="M-17 91Q0 84 17 91L15 98H-15Z" fill="#fff"/>'
    elif mood=='heroe': g+=f'<path d="M-36 90Q0 104 36 86Q30 128 0 128Q-28 126-36 90Z" fill="#5B1F24" {st(4)}/><path d="M-30 94Q0 105 31 91L28 102Q0 112-26 104Z" fill="#fff"/>'
    else: g+=f'<path d="M-24 112Q2 98 26 114" {ink} stroke-width="7"/>'
    g+=f'<path d="M0 60C-18 54-44 62-56 86C-60 95-62 102-68 106C-46 110-22 100 0 82C22 100 46 110 68 106C62 102 60 95 56 86C44 62 18 54 0 60Z" fill="{H}" {st(3)}/>'
    for a,b in((-30,136),(-14,143),(4,145),(20,141),(34,131)): g+=f'<path d="M{a} {b}v5" stroke="{H}" stroke-width="3" opacity=".6"/>'
    return g+'</g>'
def tape(d,w=22):
    f='fill="none" stroke-linejoin="round"'
    return f'<path d="{d}" {f} stroke="{K}" stroke-width="{w+8}" stroke-linecap="round"/><path d="{d}" {f} stroke="#FFF6DC" stroke-width="{w}" stroke-linecap="round"/><path d="{d}" {f} stroke="{K}" stroke-width="{w*.55}" stroke-dasharray="3 13"/>'
def phone(x,y,r,s=1): return f'<g transform="translate({x} {y}) rotate({r}) scale({s})"><rect x="-44" y="-80" width="88" height="160" rx="15" fill="{K}"/><rect x="-36" y="-68" width="72" height="136" rx="7" fill="#fff"/>{logo(0,-24,25)}<rect x="-24" y="16" width="48" height="8" rx="4" fill="#B9C0DD"/><rect x="-24" y="34" width="48" height="18" rx="9" fill="{A}"/></g>'
def mallet(x,y,r,s,ol): return f'<g transform="translate({x} {y}) rotate({r}) scale({s})"><rect x="-10" y="-20" width="20" height="190" rx="9" fill="{A}" {st(ol)}/><rect x="-92" y="-98" width="184" height="92" rx="24" fill="{B}" {st(ol)}/><rect x="-104" y="-104" width="36" height="104" rx="14" fill="{A}" {st(ol)}/><rect x="68" y="-104" width="36" height="104" rx="14" fill="{A}" {st(ol)}/></g>'
def esc(x,y,r): return f'<circle cx="{x}" cy="{y}" r="{r}" fill="#D91E2A"/><circle cx="{x}" cy="{y}" r="{r*.66}" fill="#fff"/><circle cx="{x}" cy="{y}" r="{r*.33}" fill="#D91E2A"/>'
def shoe(x,y,m,ol,s=1): return f'<g transform="translate({x} {y}) scale({m*s} {s})"><path d="M-36-36H30C36-12 100-8 100 28V38H-36Z" fill="{A}" {st(ol)}/><path d="M-36 30H100V42H-36Z" fill="{B}" {st(ol*.6)}/></g>'
def label(n,t): return f'<rect y="1240" width="1080" height="110" fill="{K}"/><text x="48" y="1311" font-size="46" font-weight="800" fill="{A}">VERSIÓN {n}</text><text x="1032" y="1309" text-anchor="end" font-size="36" font-weight="600" fill="#fff">{t}</text>'
stitch=lambda y:f'<path d="M0 {y}H1080" stroke="{A}" stroke-width="7" stroke-dasharray="38 20" stroke-linecap="round"/>'
# V1 cuerpo entero, linea gruesa, renegon
o=9
v1=f'<rect width="1080" height="1350" fill="#F6F0E2"/>{stitch(60)}<circle cx="540" cy="620" r="430" fill="#FBDFA6"/><ellipse cx="540" cy="1190" rx="270" ry="26" fill="#000" opacity=".15"/>'
v1+=limb('M492 930L478 1130',60,B,o)+limb('M588 930L602 1130',60,B,o)+shoe(478,1155,-1,o)+shoe(602,1155,1,o)
v1+=limb('M440 630L330 750L446 846',50,B,o)+limb('M640 630L764 735L800 560',50,B,o)
v1+=f'<path d="M425 600Q540 560 655 600L622 868H458Z" fill="{B}" {st(o)}/><path d="M452 850H628L652 985H556L540 930L524 985H428Z" fill="{A}" {st(o)}/>'
v1+=hand(452,850,30,o)+phone(815,465,10)+hand(803,535,32,o)+f'<path d="M784 520h38M786 540h36" stroke="{K}" stroke-width="5" stroke-linecap="round"/>'
v1+=shield(540,725,.95,o)+tape('M462 598Q446 700 452 800')+tape('M618 598Q634 660 628 760')+esc(588,640,17)
v1+=head(540,400,1.05,o,'renegon')+label(1,'Clásico · renegón')
# V2 cabezon plano, enredado
v2=f'<rect width="1080" height="1350" fill="{B}"/><circle cx="540" cy="560" r="470" fill="#4053B5"/>{stitch(60)}<ellipse cx="540" cy="1190" rx="280" ry="26" fill="#000" opacity=".25"/>'
b=lambda s:s.replace(B,'#5C78E8')
body=limb('M490 1040L420 1125',58,B,0)+limb('M590 1040L680 1105',58,B,0)+shoe(415,1145,-1,0,.95)+shoe(690,1135,1,0,.95)
body+=limb('M455 850L320 800L262 700',52,B,0)+limb('M625 850L770 830L850 760',52,B,0)
body+=f'<path d="M440 815H640L618 990H462Z" fill="{B}"/><path d="M455 970H625L648 1065H555L540 1030L525 1065H432Z" fill="{A}"/>'
v2+=b(body)+mallet(225,560,-18,.95,0)+hand(262,684,36,0)+hand(858,750,36,0)+shield(540,900,.82,0)
v2+=b(head(540,545,1.58,0,'susto',5))
v2+=f'<path d="M905 1120C760 1000 640 1130 520 1010C420 930 700 930 640 1010C580 1090 380 1100 330 1010C300 930 420 960 460 1050C500 1160 760 1190 860 1150" fill="none" stroke="#FF6B5E" stroke-width="9" stroke-linecap="round"/><g transform="translate(925 1130)"><rect x="-44" y="-52" width="88" height="104" fill="#FF6B5E"/><path d="M-44-26H44M-44 0H44M-44 26H44" stroke="#D84A40" stroke-width="6"/><rect x="-58" y="-70" width="116" height="22" rx="8" fill="{A}"/><rect x="-58" y="48" width="116" height="22" rx="8" fill="{A}"/></g>'
v2+=label(2,'Cabezón · torpe y asustado')
# V3 comic retro medio cuerpo
o=13; rays=''.join(f'<path d="M540 640L{540+1500*__import__("math").cos(i*.2618):.0f} {640+1500*__import__("math").sin(i*.2618):.0f}L{540+1500*__import__("math").cos(i*.2618+.13):.0f} {640+1500*__import__("math").sin(i*.2618+.13):.0f}Z" fill="#F7CC79"/>' for i in range(24))
v3=f'<defs><pattern id="d" width="22" height="22" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><circle cx="11" cy="11" r="5" fill="{BD}"/></pattern></defs><rect width="1080" height="1350" fill="{A}"/>{rays}'
v3+=limb('M330 960L150 1110L215 1290',104,B,o)+limb('M750 960L930 900L900 680',104,B,o)
v3+=f'<path d="M285 930Q540 830 795 930L760 1300H320Z" fill="{B}" {st(o)}/><path d="M300 960Q380 1090 350 1300H320Z" fill="url(#d)"/>'
v3+=limb('M892 600L888 480',34,S,o*.8)+hand(896,640,58,o,f'<path d="M862 628q22 12 44 2M864 655q20 10 40 2" fill="none" stroke="{K}" stroke-width="7" stroke-linecap="round"/>')
v3+=shield(540,1085,1.5,o)+tape('M400 890Q350 1050 365 1240',34)+tape('M680 890Q735 1000 715 1130',34)+esc(690,930,0)
v3+=head(520,690,1.46,o,'heroe',-4)
v3+=f'<path d="M60 40H1020V160H640L600 215L575 160H60Z" fill="#fff" {st(9)}/><text x="540" y="120" text-anchor="middle" font-size="53" font-weight="900" fill="{K}">¡No contaban con mi ChambaTex!</text>'+label(3,'Cómic retro · heroico')
with sync_playwright() as p:
    br=p.chromium.launch(); pg=br.new_page(viewport={'width':1080,'height':1350})
    for i,v in enumerate((v1,v2,v3),1):
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1350" viewBox="0 0 1080 1350" font-family="Segoe UI,Arial">{v}</svg>'
        Path(f'tio_v{i}.svg').write_text(svg,encoding='utf-8'); pg.set_content(f'<body style="margin:0">{svg}'); pg.screenshot(path=f'tio_v{i}.png')
    pg.set_viewport_size({'width':1620,'height':675})
    pg.set_content('<body style="margin:0;display:flex">'+''.join(Path(f'tio_v{i}.svg').read_text(encoding='utf-8').replace('width="1080" height="1350" viewBox','width="540" height="675" viewBox') for i in(1,2,3))); pg.screenshot(path='hoja.png'); br.close()
