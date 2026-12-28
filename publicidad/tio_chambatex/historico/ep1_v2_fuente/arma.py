s=open('ep1.html',encoding='utf-8').read().split('\n')
keep=('const B=','const cl=','const st=','const limb=','const logo=','const blink=','function eyes',' if(blink',' g+=`<ellipse',' if(lid',' const[a,b]',' g+=`<path d="M${m*14}','function mouth',' const c=mood','function headT','  if(vib)',' g+=`<path d="M0-172',' for(const m of[-1,1])g+=`<ellipse',' g+=`<path d="M0-118',' for(const m of[-1,1])g+=`<path d="M${m*39-21}',' g+=eyes(',' return g+`<g transform="translate(0 ${-k*5})"><path d="M0 60','const tape=','const phone=','function polo','const trapos=')
o=[l for l in s if l.startswith(keep)]
h=[l for l in s[:4] if '<!doctype' in l or 'datos.js' in l]
print(len(o))
open('ep2.html','w',encoding='utf-8').write(s[0].split('<script')[0]+'\n<script src=datos2.js></script><script>\n'+'\n'.join(o)+'\nconst A_=A;\n'+open('v2.js',encoding='utf-8').read()+'\n</script>')
