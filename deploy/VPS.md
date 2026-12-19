# Preparación del VPS Linux

Plantilla para un host exclusivo Ubuntu con Python 3.12, venv, PostgreSQL y Nginx. No ejecuta cambios remotos. Los ejemplos asumen una instalación nueva y el usuario sin privilegios nexus. Adapta los directorios, las credenciales y los nombres antes de usarla. Prueba primero en un entorno de ensayo.

1. Crea el usuario nexus sin acceso administrativo, un rol de PostgreSQL sin privilegios globales y una base de su propiedad. Usa el puerto de tu servidor. Bloquea acceso público a PostgreSQL y 8110. Conserva acceso SSH administrativo restringido.
2. Copia el contenido de nexus_ai en /srv/nexus/app, propiedad de nexus, sin .env ni entornos virtuales. Crea /srv/nexus/private con modo 0700 para nexus y /srv/nexus/public con lectura para Nginx. Nunca expongas private. El límite de carga del ejemplo es 512 MB por solicitud. Revisa espacio temporal, disco y límites para video.
3. Copia deploy/production.env.example a /etc/nexus/production.env y protege el archivo con propietario root, grupo nexus y modo 0640. Define un dominio real sin protocolo. Usa valores entre comillas simples compatibles con Bash y systemd. Para una base nueva genera DJANGO_SECRET_KEY con python3.12 -c "import secrets; print(secrets.token_urlsafe(64))". Para trasladar una base existente conserva su clave TOTP, la clave Google y los medios privados. Nunca cargues configuración de prueba en una cuenta real. En Google registra el retorno HTTPS de producción, sin mezclarlo con localhost.
4. Con copia verificable de los datos y como nexus ejecuta en Bash

~~~bash
cd /srv/nexus/app
set -a
source /etc/nexus/production.env
set +a
bash deploy/preparar.sh
~~~

Lee los avisos y el plan de migración. El script crea el entorno e instala paquetes. El segundo paso aplica migraciones y genera estáticos.

~~~bash
bash deploy/preparar.sh --aplicar
.venv/bin/python manage.py createsuperuser
~~~

Omite createsuperuser si ya existe una cuenta administrativa. Protege esa cuenta con 2FA antes de dar acceso público.

5. Un administrador del VPS debe revisar y copiar nexus.service a /etc/systemd/system, comprobar las rutas y ejecutar systemctl daemon-reload y systemctl enable --now nexus. Solo se confía en la cabecera proxy desde el loopback. No ejecutes otros servicios no confiables en ese host.
6. Configura DNS y un certificado válido con renovación. Adapta nginx.conf.example y habilita el sitio en Nginx. Revisa nginx -t antes de recargar. Mantén ocultos parámetros OAuth en registros de cualquier proxy. Verifica HTTPS, redirección HTTP, /health/, /acceso/, /seguridad/, /admin/, las galerías privadas, OAuth y streaming. Comprueba que /media/ nunca sirve archivos y que ningún otro sitio sirve el directorio privado.
7. HSTS inicial de una hora limitado al host. Los avisos W005 y W021 son esperados. No extiendas HSTS a subdominios sin comprobar HTTPS en todos ellos. La precarga no se solicita. La configuración usa un trabajador con límites de peticiones en memoria local. Para escalar, usa límites compartidos y prueba la concurrencia antes de añadir procesos.
8. Programa clearsessions, una política de conservación para Device y Audit y respaldos cifrados externos de PostgreSQL, medios y claves. Prueba su restauración. Ante un fallo vuelve a la versión anterior y restaura el respaldo correspondiente en un entorno separado antes de cambiar el tráfico. Revisa la configuración de correo, protección de registros y permisos antes de habilitar cuentas reales.
