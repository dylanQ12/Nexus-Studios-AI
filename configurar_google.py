"""Asistente opcional para desarrollo local en Windows."""
import json
import os
from pathlib import Path
from cryptography.fernet import Fernet
from tkinter import Tk, filedialog

root = Tk()
root.withdraw()
name = filedialog.askopenfilename(title="Selecciona el JSON de cliente web de Google",filetypes=[("Cliente web","*.json")])
root.destroy()
if not name:
    raise SystemExit("Cancelado.")
data = json.loads(Path(name).read_text(encoding="utf-8-sig")).get("web",{})
client,secret = data.get("client_id",""),data.get("client_secret","")
callback = "http://127.0.0.1:8000/google/retorno/"
if not client.endswith(".apps.googleusercontent.com") or not secret or callback not in data.get("redirect_uris",[]):
    raise SystemExit("Comprueba que sea una aplicación web con el retorno exacto "+callback)
if any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._" for c in client+secret):
    raise SystemExit("Formato de credencial desconocido.")
target = Path(os.environ["LOCALAPPDATA"])/"NexusStudios"/"google.env"
target.parent.mkdir(exist_ok=True,parents=True)
if target.exists():
    raise SystemExit("Ya existe una configuración. Se conserva la clave anterior.")
with target.open("x",encoding="utf-8") as f:
    f.write(f"NEXUS_GOOGLE_ID={client}\nNEXUS_GOOGLE_SECRET={secret}\nNEXUS_GOOGLE_KEY={Fernet.generate_key().decode()}\n")
print("Configuración creada en",target,". Reinicia Django.")
