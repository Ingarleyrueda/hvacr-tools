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

## Checkout comercial (P0.2, desarrollo)

La nueva ruta `/billing/square/checkout/` está cerrada por defecto. No habilitar
`SQUARE_PRO_PUBLIC_ENABLED` antes de aprobar términos/privacidad, soporte,
cancelación, pruebas de producción controladas y reconciliación periódica.

- `SQUARE_PRO_PUBLIC_CHECKOUT_CAP`: límite total de intentos comerciales, incluidos
  los abandonados (1–50, y limitado por la capacidad global diaria y mensual de IA).
- `SQUARE_PRO_PUBLIC_TERMS_VERSION`: versión de condiciones aprobadas; el consentimiento
  de cobro recurrente queda registrado por cuenta. La pantalla todavía no incorpora
  términos y privacidad completos.
- Se requiere configuración de producción de Square y webhook firmado, PostgreSQL
  y disponibilidad de IA comercial.
- Una compra registra un único intento idempotente. La vuelta del navegador consulta
  el pago, pero nunca otorga acceso por sí sola.
- Una factura firmada se dirige por orden exacta o nota opaca del pago. La nota no
  prueba pago: se comprueban de nuevo orden, factura, cliente, suscripción y periodo.
  Confirmar en prueba real que Square conserva la nota en el pago de la suscripción.
- Si Square omite la nota o el usuario cierra el navegador, ejecutar periódicamente
  `python manage.py reconcile_pending_pro` (máximo cinco intentos por ejecución,
  solo consultas a Square). La tarea periódica todavía debe configurarse y probarse.
- Pausar nuevas ventas no impide la verificación de intentos existentes.
- La reactivación de suscripciones antiguas requiere un flujo explícito y no crea
  automáticamente un segundo cobro. No habilitar ventas hasta verificar cancelación
  y renovación completas.
