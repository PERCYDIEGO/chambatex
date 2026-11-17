import json, collections

path = r"D:/proyectos/hipertex/hipertex-avisos/datos/avisos.jsonl"
lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
print("lines:", len(lines))

keys = set()
img = []
for l in lines:
    try:
        o = json.loads(l)
    except Exception:
        continue
    keys.update(o.keys())
    if "imagen" in o:
        img.append((o.get("perfil") or "") + "|" + str(o.get("imagen"))[:100])

print("KEYS:")
for k in sorted(keys):
    print(" ", k)

print("IMAGEN SAMPLE:")
for x in img[:14]:
    print(" ", x)
