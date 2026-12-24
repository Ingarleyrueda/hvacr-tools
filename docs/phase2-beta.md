# Fase 2 — FUERA DE LA VAN (beta)
- Estudiante: inicia un plan de 90 días con una meta y 13 semanas de compromisos sugeridos. Las dos áreas con menor puntuación al iniciar el plan se trabajan primero. El alumno agrega compromisos y marca/reabre tareas.
- Mentor: panel /mentor/ para cuentas staff con permisos explícitos de vista y cambio de MentorshipPlan, o superusuarios. Puede consultar estudiantes activos no staff, asignar compromisos y compartir comentarios; no se permite acceso a alumnos.
- Métricas: ticket promedio estimado, comparación entre primer y último mes registrado. No sustituye informes contables. El plan actual es un único ciclo por cuenta; todavía no se archivan ni reinician ciclos.
- Revisión: ejecutar `python manage.py test` y `python manage.py makemigrations --check --dry-run`.

## Ambiente de prueba
No usar datos reales hasta conectar la base beta independiente. SQLite en el servicio gratuito de Render se pierde al reiniciar/republicar. Para conectar PostgreSQL, copiar la URL interna de **hvacr-beta-db** desde el panel de Render a la variable **DATABASE_URL** del servicio **hvacr-tools-beta** únicamente. No copiar credenciales a GitHub ni enviarlas por chat. Nunca utilizar la base de producción.

## Crear la cuenta del mentor de forma segura
Cuando la base beta esté conectada, definir temporalmente en el panel Environment de **hvacr-tools-beta**:
- MENTOR_BOOTSTRAP_EMAIL: correo único de mentor (no usar una cuenta de estudiante existente).
- MENTOR_BOOTSTRAP_PASSWORD: contraseña privada de al menos 16 caracteres, única y fuerte.
El comando `seed_data` ejecutado al arrancar llama a `provision_mentor` si se proporcionan las variables. Crea la cuenta staff con permisos restringidos; jamás eleva una cuenta existente ni modifica su contraseña. Iniciar sesión y abrir /mentor/. Retirar ambas variables después de comprobar que la cuenta persiste; será necesario un nuevo despliegue al guardar los cambios. No subir credenciales al repositorio.

En instalaciones con acceso a terminal, se puede ejecutar directamente `python manage.py provision_mentor` con las dos variables en el entorno privado.
