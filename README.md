# Nexus Studios AI

Plataforma web modular en Django que integra gestión operativa, portal de clientes, facturación, sitio público/portafolio, chat multi-rama y orquestación de inteligencia artificial (remota y local).

## Módulos principales (`apps/`)

* **accounts:** autenticación, perfiles y administración de cuentas.
* **ai:** proveedores de IA (`providers.py`), políticas (`policy.py`), dirección (`direction.py`) y comando de enrutamiento (`nexus_router.py`).
* **billing:** registros contables, balances (`balances.py`), exportaciones (`exports.py`), borradores fiscales y utilidades SRI (`sri.py`).
* **chats:** conversaciones, ramas (`branches.py`), generación (`generation.py`) y renderizado (`rendering.py`).
* **core:** utilidades y vistas base.
* **dashboard:** escritorio operativo (`desk.py`), analítica (`analytics.py`) y operaciones (`operations.py`).
* **integrations:** integraciones externas, incluyendo flujo con Google (`google.py`).
* **knowledge:** base de conocimiento, FAQs y búsqueda (`search.py`).
* **portal:** espacio de cliente (`client.py`), pruebas (`proofs.py`), estudio (`studio.py`) y funciones premium (`premium.py`).
* **portfolio:** portafolio y estudio web con historial de páginas.
* **public_site:** sitio público y editor (`editor.py`).
* **safety:** middleware (`middleware.py`), modelos y vistas de seguridad y moderación.
* **services:** catálogo y administración de servicios.

## Estructura del proyecto

```text
Nexus-Studios-AI/
├── apps/                  # 13 aplicaciones modulares de Django
├── config/                # settings.py, production.py, urls.py, wsgi.py, asgi.py
├── deploy/                # VPS.md, nginx/brotli.conf.example, nexus.service, preparar.sh
├── static/                # Estilos, scripts, fuentes locales, avatares y recursos en cine/
├── templates/             # Plantillas HTML (desk, chat, portal, billing, cinema, etc.)
├── tests/                 # Suite de pruebas unitarias, integración y rendimiento
├── configurar_google.py   # Configuración auxiliar de integración con Google
├── preparar.py            # Script de preparación del proyecto
├── iniciar.cmd            # Arranque rápido en Windows
├── instalar.cmd           # Instalación rápida en Windows
├── manage.py              # CLI de administración de Django
├── requirements.txt       # Dependencias de Python
├── .env.example           # Plantilla de variables de entorno (desarrollo)
├── SECURITY.md            # Lineamientos de seguridad
└── CHANGELOG.md           # Registro de cambios
```

## Requisitos previos

* Python 3.x
* Git
* Entorno virtual (`.venv`)

## Instalación y puesta en marcha

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/dylanQ12/Nexus-Studios-AI.git
   cd Nexus-Studios-AI
   ```

2. **Crear y activar el entorno virtual e instalar dependencias:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   *(En Windows también dispones de los scripts `instalar.cmd` e `iniciar.cmd` en la raíz).*

3. **Configurar variables de entorno:**
   Copia `.env.example` como `.env` y completa tus credenciales locales (para servidor usa `deploy/production.env.example`).

4. **Aplicar migraciones y levantar el servidor:**
   ```powershell
   python manage.py migrate
   python manage.py runserver
   ```

## Pruebas

Ejecuta la suite de pruebas de Django ubicada en `tests/`:

```powershell
python manage.py test
```

## Despliegue y buenas prácticas

* Consulta `deploy/VPS.md`, `deploy/nexus.service`, `deploy/nginx.conf.example` y `deploy/brotli.conf.example` para el despliegue en servidor.
* Verifica `.gitignore` y `SECURITY.md` antes de subir cambios para mantener `.venv/`, `.env` y credenciales fuera del repositorio.
* Ten en cuenta el peso de los archivos multimedia en `static/cine/` (videos y recursos en alta definición) al clonar o respaldar el proyecto.

## Autor

* **Dylan Arturo Quintanilla Mosquera** — [github.com/dylanQ12](https://github.com/dylanQ12)