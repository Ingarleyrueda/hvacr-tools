# Ignición HVAC/R · FUERA DE LA VAN

Plataforma empresarial en español para técnicos y propietarios de empresas HVAC/R.
Dominio: https://ignicionhvacr.com.

## Producto

- FREE: Termómetro Empresarial, Cotiza con Ganancia, herramientas y guías empresariales.
- PRO: USD 29/mes; asistentes de IA con límites de uso y disponibilidad del servicio.
- Mentorías separadas: sesión individual, acompañamiento de seis meses e implementación.
- Panel del estudiante, indicadores, plan de 90 días, academia y comunidad.

## Desarrollo y pruebas

Django 5.2, plantillas Django, PostgreSQL en producción. Para desarrollo local:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py check
python manage.py test
python manage.py runserver
```

No guardar credenciales, bases de datos, archivos .env ni claves del proveedor en Git.

## Estado de lanzamiento comercial (P0, issue #23)

La integración de Square cuenta con flujos privados de prueba y reconciliación.
La compra pública **no está habilitada**. Antes de abrirla, comprobar:

- Precio, periodicidad, consentimiento y portal de cancelación.
- Vinculación inequívoca de pago, factura, cliente, suscripción y usuario local.
- Webhooks firmados, idempotentes, renovación, impago, reembolso y fin de acceso.
- Protección contra cobros duplicados y permisos por cuenta.
- Límites de IA por usuario (100/mes, 10/día), capacidad global y apagado seguro.
- Aviso de privacidad, condiciones, soporte y recuperación de cuenta.
- Backups y procedimiento de restauración de PostgreSQL.

No habilitar cobros públicos por cambiar un texto o una bandera general de piloto.
La activación debe depender de un pago validado en el servidor, no de la redirección.

## Producción

Render aloja la aplicación con PostgreSQL administrado, HTTPS y secretos de entorno.
El webhook de Square se encuentra en `/billing/square/webhook/`. Mantener las claves
de producción separadas de sandbox. Las modificaciones se revisan en ramas y PR;
no desplegar ni cambiar banderas comerciales sin aprobación.
