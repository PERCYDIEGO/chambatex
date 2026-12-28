import re
s=open('real.py',encoding='utf-8').read().split("if __name__")[0].replace('gemini-3.8-flash-tts','gemini-3.8-flash-lite-tts').replace('time.sleep(25)','time.sleep(22)')
exec(s)
J=[('B',5,'Algenib',B[5][1],TI+B[5][2]),('B','t3','Algenib','Tranquila, sobri. ¡Yo mismo remallo, pe!',TI+'Se hace el experto, confiado y presumido.'),
('B','t9','Algenib','Chamba Tex te conecta. Tú cierras el trato.',TI+'Cierre cálido y seguro, mirando al público.'),
('R','r4','es-419-assistant-13','¡Tío, ya me respondió! ¡Viene el lunes a la prueba!',RO+'Emocionada, feliz, aliviada.')]
with ThreadPoolExecutor(2) as p:print(list(p.map(lambda j:gen(*j),J)))
