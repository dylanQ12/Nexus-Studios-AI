# Nexus AI 1.0.0 · Fase 2

Si tienes instalada la fase 1, consulta FASE_2.md. Lo siguiente describe una instalación nueva.

## Windows 10/11 y VS Code

1. Extrae la carpeta nexus_ai y ábrela en VS Code. Abre Terminal → Nueva terminal (PowerShell). Comprueba que `py -3.12 --version` funciona. Instala Python 3.12 con el lanzador de Windows si falta.
2. Instala PostgreSQL 18 con SQL Shell (psql). Abre SQL Shell como postgres, en la base postgres, con el puerto 5432. En una instalación nueva ejecuta cada línea por separado. La segunda pide una clave para la aplicación. Guárdala localmente.

```sql
CREATE ROLE nexus_app LOGIN;
\password nexus_app
CREATE DATABASE nexus_ai OWNER nexus_app;
```

3. En PowerShell, desde la carpeta que contiene manage.py, ejecuta:

```powershell
.\instalar.cmd
```

El instalador crea .venv, instala paquetes, pide la clave de nexus_app, genera .env y aplica migraciones. Si cambiaste puerto, usuario o base, edita .env y vuelve a ejecutar el instalador. Un error de conexión suele indicar que el servicio está detenido o PGPORT es incorrecto. Si falla la autenticación, revisa PGUSER y PGPASSWORD. Las variables del sistema tienen prioridad sobre .env.

4. Crea el superadministrador de Nexus y arranca el servidor.

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
.\iniciar.cmd
```

5. Abre http://127.0.0.1:8000/ e ingresa con el nombre de usuario y contraseña de Django. En Administrar cuentas crea cuentas individuales y elige un rol. Para detener el servidor pulsa Ctrl+C. En las siguientes sesiones solo ejecuta iniciar.cmd.

## Acceso y módulos

- Cliente entra en /portal/ y ve su cuenta.
- Empleado entra en /panel/. Administrador también consulta /panel/equipo/.
- Superadministrador usa el indicador is_superuser de Django y dispone de /admin/. Su rol operativo queda subordinado al privilegio técnico. Solo se crea por createsuperuser. El panel técnico conserva la apariencia propia de Django.
- /clave/ cambia la contraseña. /salir/ requiere POST. /health/ comprueba la base sin exponer errores internos.
- La preferencia de tema se guarda en el navegador. Automático responde al sistema operativo. La foto de muestra proviene de https://images.unsplash.com/photo-1470770841072-f978cf4d019e y el monograma es provisional. Los cuatro avatares se eligen al editar una cuenta.
- Las aplicaciones están en apps/. La configuración está en config/, las vistas HTML en templates/ y los recursos en static/.

## Verificación

Para ejecutar las pruebas usa una instancia de desarrollo donde el rol pueda crear la base temporal test_nexus_ai. Si el rol local carece del permiso, en SQL Shell como postgres ejecuta `ALTER ROLE nexus_app CREATEDB;` y al finalizar `ALTER ROLE nexus_app NOCREATEDB;`. Evita dar este permiso en producción.

```powershell
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

Se verificaron migraciones, 17 pruebas Django y navegación en Chromium sobre Linux con PostgreSQL 18.7. Los lanzadores de Windows quedan pendientes de prueba en Windows.

## Alcance pendiente

Galerías privadas, proyectos, gestión de sesiones, 2FA, OAuth, IA, facturación SRI, analítica, integraciones y despliegue VPS corresponden a entregas posteriores. El portal y el panel siguen en su versión base. No se incluyen cuentas, claves ni datos privados.
