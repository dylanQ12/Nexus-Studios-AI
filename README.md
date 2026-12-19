Nexus Studios AI

Plataforma integral de gestión empresarial, producción audiovisual e inteligencia artificial.

"Versión" (https://img.shields.io/badge/versión-1.0.1--dev-8055d9)
"Django" (https://img.shields.io/badge/Django-5.2_LTS-092e20)
"Python" (https://img.shields.io/badge/Python-3.12-3776ab)
"PostgreSQL" (https://img.shields.io/badge/PostgreSQL-18.7-336791)
"Estado" (https://img.shields.io/badge/estado-mantenimiento-orange)
"Arquitectura" (https://img.shields.io/badge/arquitectura-modular-blue)

Descripción

Nexus Studios AI es una plataforma web de gestión empresarial orientada a estudios audiovisuales, profesionales creativos y organizaciones que requieren centralizar sus operaciones administrativas, comerciales y multimedia mediante herramientas digitales e inteligencia artificial.

El proyecto está desarrollado sobre Django y PostgreSQL, con una arquitectura modular diseñada para facilitar su mantenimiento, escalabilidad, seguridad y evolución tecnológica.

Estado del proyecto

Versión de referencia: 1.0.0

Versión en desarrollo: 1.0.1-dev

Fase actual: mantenimiento, estabilización, auditoría de seguridad y pruebas integrales.

El desarrollo actual prioriza la consolidación de funcionalidades existentes, la reducción de deuda técnica y la preparación para entornos de producción.

Funcionalidades

Gestión empresarial

- Administración de usuarios, empleados y clientes.
- Gestión de roles y permisos.
- CRM y seguimiento de clientes.
- Gestión financiera y comercial.
- Proformas y documentación comercial.
- Analítica empresarial.

Producción audiovisual

- Portafolio de servicios y proyectos.
- Gestión de contenido multimedia.
- Galerías privadas para clientes.
- Descarga de archivos y paquetes ZIP.
- Administración del contenido del sitio web.

Inteligencia artificial

- Interfaz de conversaciones con IA.
- Generación de respuestas mediante streaming.
- Historial de conversaciones.
- Integración con proveedores de inteligencia artificial.
- Control de solicitudes y tratamiento de errores.

Seguridad

- Autenticación y autorización de usuarios.
- Autenticación de dos factores (2FA).
- Gestión de sesiones.
- Protección CSRF.
- Content Security Policy (CSP).
- Configuración mediante variables de entorno.
- Separación de recursos públicos y privados.
- Configuración específica para producción.

La disponibilidad y el grado de validación de cada funcionalidad dependen del estado de implementación y de las pruebas correspondientes.

Tecnologías

Componente| Tecnología
Backend| Django 5.2 LTS
Lenguaje| Python 3.12
Base de datos| PostgreSQL 18.7
Frontend| HTML5, CSS3 y JavaScript
Servidor ASGI| Uvicorn
Cliente HTTP| HTTPX
Procesamiento de imágenes| Pillow
Autenticación TOTP| PyOTP
Control de versiones| Git y GitHub

Las versiones exactas de las dependencias se encuentran en "requirements.txt".

Arquitectura

Nexus-Studios-AI/
├── apps/
├── config/
├── deploy/
├── static/
├── templates/
├── tests/
├── .env.example
├── .gitignore
├── CHANGELOG.md
├── README.md
├── SECURITY.md
├── configurar_google.py
├── instalar.cmd
├── iniciar.cmd
├── manage.py
├── preparar.py
└── requirements.txt

Requisitos

- Python 3.12.
- PostgreSQL compatible con la configuración del proyecto.
- Git.
- Entorno virtual de Python.
- Credenciales de los servicios externos que se deseen habilitar.

Instalación

Clonar el repositorio:

git clone https://github.com/dylanQ12/Nexus-Studios-AI.git
cd Nexus-Studios-AI

Crear un entorno virtual:

python -m venv .venv

Activar el entorno virtual en Windows:

.venv\Scripts\activate

Instalar las dependencias:

python -m pip install -r requirements.txt

Crear el archivo ".env" utilizando ".env.example" como referencia y configurar las credenciales de PostgreSQL.

Aplicar las migraciones:

python manage.py migrate

Crear un administrador:

python manage.py createsuperuser

Iniciar el servidor de desarrollo:

python manage.py runserver

Acceder a:

http://127.0.0.1:8000/

Pruebas y mantenimiento

Ejecutar las comprobaciones de Django:

python manage.py check

Comprobar migraciones pendientes:

python manage.py makemigrations --check --dry-run

Ejecutar las pruebas automatizadas:

python manage.py test

Las auditorías de dependencias, seguridad, cobertura y rendimiento forman parte del proceso de estabilización.

Despliegue en producción

Antes de realizar un despliegue público se debe verificar:

- Configuración de HTTPS.
- Variables de entorno y gestión segura de secretos.
- Configuración de hosts permitidos.
- Seguridad de sesiones y cookies.
- Protección de archivos privados.
- Copias de seguridad y restauración de PostgreSQL.
- Límites de almacenamiento y solicitudes.
- Configuración del servidor ASGI.
- Monitorización y registro de errores.
- Validación de la configuración de producción.

El servidor de desarrollo de Django no debe utilizarse como servidor de producción.

Estrategia de versionado

El proyecto adopta el versionado semántico (SemVer).

- "main": versiones consolidadas.
- "develop": desarrollo, mantenimiento y pruebas.
- "feature/*": funcionalidades independientes.
- "fix/*": correcciones específicas.
- "release/*": preparación de versiones.

Hoja de ruta

- [ ] Auditoría integral de arquitectura y código.
- [ ] Auditoría de dependencias y secretos.
- [ ] Consolidación de permisos y aislamiento de clientes.
- [ ] Ampliación de pruebas automatizadas.
- [ ] Optimización de consultas y rendimiento.
- [ ] Implementación de integración continua.
- [ ] Validación de copias de seguridad y restauración.
- [ ] Pruebas de despliegue en producción.
- [ ] Consolidación de la versión estable 1.0.1.

Seguridad

Consultar "SECURITY.md" (SECURITY.md) para obtener información sobre la política de seguridad y el procedimiento de comunicación de vulnerabilidades.

No publicar claves API, contraseñas, archivos de configuración privados ni información confidencial.

Historial de cambios

Consultar "CHANGELOG.md" (CHANGELOG.md).

Autor

Dylan Quintanilla

GitHub: https://github.com/dylanQ12

Licencia

Consultar las condiciones de licencia y distribución establecidas por el titular del proyecto.

---

Nexus Studios AI — Gestión empresarial, creatividad audiovisual e inteligencia artificial.