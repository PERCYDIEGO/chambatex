import os,json,urllib.request,subprocess
k=os.environ.get('GEMINI_API_KEY') or subprocess.run(['powershell','-NoProfile','-Command',"[Environment]::GetEnvironmentVariable('GEMINI_API_KEY','User')"],capture_output=True,text=True).stdout.strip()
print('clave',bool(k))
try:
    r=json.load(urllib.request.urlopen(urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000',headers={'x-goog-api-key':k}),timeout=30))
    for m in r['models']:
        if 'tts' in m['name'] or 'audio' in m['name']:print(m['name'],m.get('supportedGenerationMethods'))
except urllib.error.HTTPError as e:print(e.code,e.read()[:300])
