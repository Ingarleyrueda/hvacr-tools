# HVACR Tools

Prototipo web para una plataforma de apoyo técnico HVACR: calculadoras, guía de diagnóstico, búsqueda de piezas y una academia con los 6 mundos de la mentoría "Técnico a Empresario".

Stack: Django 5.2, PostgreSQL, templates Django. Sin framework JS en esta versión.

## Qué incluye

- Cuentas con email/contraseña (Django auth), perfil de técnico o dueño de empresa.
- Calculadoras:
  - Caudal de aire requerido (CFM) desde BTU/h y ΔT.
  - Conversión de BTU/h a toneladas.
  - Estimación exploratoria de carga por área (cribado, no diseño).
  - Guía de carga de refrigerante (no calcula carga; ordena el procedimiento con datasheet).
- Diagnóstico guiado: equipo, refrigerante, tipo de sistema, síntomas y lecturas opcionales; genera un checklist de verificación y notas de seguridad. Es reglas, no IA todavía.
- Búsqueda de piezas por número, descripción, categoría o modelo. Catálogo vacío hasta que cargues datos (admin).
- Academia: 6 mundos semillados, lecciones y registro de ingreso.
- Billing: plan inicial **Acceso mensual USD 27** (sin plan anual por ahora), modelos de suscripción/evento y endpoint de webhook de Square con verificación de firma. La conexión real a Square y el mapeo de suscripciones está pendiente.
- Modo piloto: `PILOT_ACCESS=1` habilita las herramientas sin suscripción. Ponelo en `0` antes de cobrar.

## Correr en este entorno

Usé Python 3.12 y un venv en `/opt/data/venvs/hvacr-pg`. El servidor local corre en `http://127.0.0.1:8000`.

```bash
cd /opt/data/hvacr-platform
/opt/data/venvs/hvacr-pg/bin/python manage.py migrate
/opt/data/venvs/hvacr-pg/bin/python manage.py seed_data
/opt/data/venvs/hvacr-pg/bin/python manage.py runserver 127.0.0.1:8000
```

Usuario de prueba: `demo@example.com` / `Demo12345!`

Para un equipo nuevo:

```bash
uv venv /opt/data/venvs/hvacr-pg --python 3.12
uv pip install --python /opt/data/venvs/hvacr-pg/bin/python -r requirements.txt
```

## PostgreSQL

Este entorno no tiene un servicio PostgreSQL del sistema, así que el desarrollo usa `pgserver`, que levanta una instancia local desde paquetes empaquetados. La conexión queda en `.env` como `DATABASE_URL=postgresql://postgres:@/postgres?host=/opt/data/cache/scratch/pgdata`.

Eso es solo para desarrollo/este servidor (el venv ya tiene `pgserver`; para replicarlo: `uv pip install pgserver`, que tiene wheel hasta Python 3.12). Para producción usá un PostgreSQL administrado y poné la `DATABASE_URL` real:

```env
DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DBNAME
```

`pgserver` no va en `requirements.txt` porque no es una dependencia de la aplicación.

## Square

- Endpoint: `/billing/square/webhook/`.
- Verifica la firma con `SQUARE_WEBHOOK_SIGNATURE_KEY` y guarda el evento en `PaymentEvent`.
- Pendiente antes de producción: mapear el evento a `Subscription`, actualizar estado/periodo y habilitar/deshabilitar acceso. No confiar en el retorno del checkout.
- Para el flujo de suscripción hay que crear el producto/plan en Square y usar su checkout o subscription API; las tarifas y el sales tax se configuran allí.

## Publicar (producción)

Ruta recomendada para esta app: un servicio web de tipo PaaS (por ejemplo Render) + PostgreSQL gestionado. Ventaja: despliegue desde GitHub, HTTPS automático y dominio personalizado. Costo aproximado: servicio web desde ~$7/mes, Postgres gestionado desde ~$6/mes, más almacenamiento; el dominio de GoDaddy es renovación anual. Verificá precios vigentes. Las comisiones de Square son aparte.

Pasos:

1. Subir el código a un repo de GitHub (privado). No commitear `.env`.
2. Crear servicio web en Render conectado al repo. Build: `pip install -r requirements.txt`. Start: `sh -c "python manage.py migrate --noinput && python manage.py seed_data && gunicorn config.wsgi:application --workers 3 --bind 0.0.0.0:$PORT --timeout 120"`. WhiteNoise sirve los static files.
3. Crear PostgreSQL gestionado y usar su `DATABASE_URL`. Variables de entorno: `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS=tudominio`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://tudominio`, `DJANGO_SECRET_KEY` (generada), `SQUARE_WEBHOOK_SIGNATURE_KEY`. `PILOT_ACCESS=0` solo cuando esté Square listo.
4. En GoDaddy, agregar el dominio/CNAME o A que indique Render. No cambies nameservers si tenés email u otro servicio en GoDaddy; usá solo los registros que pida el host. HTTPS lo emite el host.
5. Configurar en Square la URL de webhook `https://tudominio/billing/square/webhook/` y la clave de firma. Probar en sandbox antes de cobrar.
6. Probar login, una calculadora, una sesión de diagnóstico y un pago/ suscripción en modo sandbox. Luego desactivar piloto.

Si preferís un VPS, servís Django con Gunicorn + Nginx/Caddy, PostgreSQL gestionado o local con respaldos, y mismo DNS/HTTPS. Cuesta menos a escala pero exigirá más mantenimiento.

## Seguridad y alcance

- Las calculadoras son deterministas y muestran supuestos y advertencias. La estimación por área es un cribado, no Manual J/S/D ni un diseño.
- El diagnóstico es una guía de verificación. No reemplaza la inspección en campo, la normativa eléctrica de refrigerantes ni el criterio de un profesional habilitado.
- La base de conocimiento no se cargó: si usás manuales o documentación de internet, respetá derechos de autor y licencias; preferí material oficial, público o con permiso.
- Antes de producción: `DJANGO_DEBUG=0`, `SECRET_KEY` fuerte, HTTPS, cookies seguras, límites de rate, backup de Postgres y revisión de permisos de admin.

## Tests y smoke

```bash
/opt/data/venvs/hvacr-pg/bin/python manage.py test
/opt/data/venvs/hvacr-pg/bin/python smoke_test.py
```

El smoke test cubre home, login, calculadoras, diagnóstico, partes, academia y cálculo guardado.

## Siguiente paso natural

1. Conectar Square suscripciones y webhooks reales; desactivar piloto.
2. Agregar base de conocimiento (manuales/SOPs) y un asistente RAG sobre ella.
3. Cargar catálogo de partes por marcas/modelo.
4. Cargar lecciones reales de los 6 mundos y evaluación.
5. Definir qué cálculo pasa a ser calculadora oficial con validación de ingeniería.
