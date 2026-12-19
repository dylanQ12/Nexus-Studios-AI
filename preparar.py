"""Crea la configuración local sin sobrescribir credenciales."""
import secrets
from pathlib import Path
from getpass import getpass
from dotenv import set_key

base = Path(__file__).resolve().parent
path = base / ".env"
if path.exists():
    raise SystemExit("Ya existe .env. Revisa los valores en VS Code.")
password = getpass("Clave PostgreSQL de nexus_app (no se mostrará): ")
if not password:
    raise SystemExit("La clave no puede estar vacía.")
with path.open("x", encoding="utf-8") as stream:
    stream.write((base / ".env.example").read_text(encoding="utf-8"))
set_key(str(path), "DJANGO_SECRET_KEY", secrets.token_urlsafe(64))
set_key(str(path), "PGPASSWORD", password.replace(chr(92), chr(92)*2))
