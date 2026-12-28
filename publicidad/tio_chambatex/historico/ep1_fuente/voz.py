import asyncio,edge_tts,subprocess,json
R,T=('es-PE-CamilaNeural','+12%','+8Hz'),('es-PE-AlexNeural','+8%','-16Hz')
L=[('r1',R,'¡El martes entrego trescientos polos, y se me fue la remalladora!'),
('r2',R,'Si no cumplo, pierdo al cliente. ¿Y ahora quién podrá coserme esto?'),
('t1',T,'¡Yo! ¡El Tío Chamba, Tex!'),
('t2',T,'Lo hice a propósito. Era parte del patrón.'),
('t3',T,'Tranquila, sobrina. ¡Yo mismo remallo!'),
('r3',R,'¡Tío! ¡Cosió la manga con el cuello!'),
('t4',T,'Ya, ya. Mejor saco mi arma secreta.'),
('t5',T,'Entras a Chamba, Tex, y buscas personal por oficio y zona.'),
('t6',T,'Miras su experiencia, y le escribes directo.'),
('r4',R,'¡Ya me respondió! ¡Viene el lunes a la prueba!'),
('t7',T,'¡No contaban con mi Chamba, Tex!'),
('r5',R,'Tío, ¿quién es Esperanza?'),
('t8',T,'Nadie, sobrina. Nadie.'),
('t9',T,'Chamba, Tex te conecta. Tú cierras el trato.')]
async def g(k,v,x):
    await edge_tts.Communicate(x,v[0],rate=v[1],pitch=v[2]).save(f'voz/{k}.mp3')
    subprocess.run(['ffmpeg','-v','error','-y','-i',f'voz/{k}.mp3','-af','silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse','-ar','44100','-ac','1',f'voz/{k}.wav'],check=True)
async def m(): await asyncio.gather(*[g(*l) for l in L])
asyncio.run(m())
import wave
print({k:round(wave.open(f'voz/{k}.wav').getnframes()/44100,2) for k,_,_ in L})
