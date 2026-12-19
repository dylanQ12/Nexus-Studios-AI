# Seguridad de desarrollo

Usa DJANGO_DEBUG=1 únicamente en el equipo local. Nunca publiques .env ni utilices runserver en producción. Los tokens CSRF y las sesiones se gestionan con Django. El límite de acceso de 15 intentos por IP en cinco minutos usa memoria de proceso y se reinicia al acceder correctamente. Antes del despliegue centraliza el límite entre procesos y cubre también el acceso técnico en el proxy.

Antes de publicar, configura secretos independientes, hosts explícitos, HTTPS, proxy confiable, archivos estáticos, auditoría y copias de seguridad. Revisa DJANGO_DEBUG=0 y ejecuta manage.py check --deploy. Quedan dos avisos HSTS (W005 y W021). Evalúa subdominios y precarga solo después de comprobar el dominio y su cobertura HTTPS. Comprueba las actualizaciones de seguridad y vuelve a ejecutar las pruebas antes de desplegar.
