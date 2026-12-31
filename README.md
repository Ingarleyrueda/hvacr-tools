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

## P0.3–P0.5: condiciones, soporte, recuperación y cancelación

- Términos y privacidad: rutas públicas bajo `/accounts/terminos/` y
  `/accounts/privacidad/`; versión `ignicion-2026-12-30-v1`, responsable
  AR Engineering LLC. El texto se marca en revisión hasta aprobarlo.
  No poner `IGNICION_LEGAL_APPROVED_VERSION` ni `SQUARE_PRO_PUBLIC_TERMS_VERSION`
  a la versión aprobada antes de revisar contenido y operación.
- Soporte: `/accounts/soporte/`, contacto aprobado por el propietario. Política:
  cancelar en cualquier momento; solicitudes de devolución evaluadas caso por caso.
- Recuperación: `/accounts/recuperar/`, enlaces Django de una hora, host canónico
  HTTPS, respuesta genérica, límites de 3 por correo y 60 globales por hora.
  No habilitar el backend de consola. Configurar en Render **sin exponer secretos**:
  `DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`,
  `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_HOST_USER`,
  `DJANGO_EMAIL_HOST_PASSWORD`, `DJANGO_DEFAULT_FROM_EMAIL`,
  `DJANGO_EMAIL_USE_TLS` / `DJANGO_EMAIL_USE_SSL` (exactamente uno),
  `IGNICION_RESET_EMAIL_ENABLED=1`. Habilitar solo después de verificar el remitente
  y recibir un mensaje real de prueba. El correo de soporte no equivale a un
  remitente SMTP autenticado.
- Gestión de suscripción: `/billing/mi-suscripcion/`. Solo cuenta autenticada
  con suscripción Square vinculada y verificada. Cancelación programada al final
  del periodo, confirmación explícita, verificación remota de identificadores.
  Si la respuesta es ambigua se guarda la solicitud pendiente, sin repetir el POST;
  consultar estado y escalar a soporte. `SQUARE_PRO_SELF_CANCEL_ENABLED=0` por defecto;
  no activar hasta prueba de producción controlada y revisión de permisos.
- La capacidad de checkout público exige cancelación disponible, correo de
  recuperación configurado y versión legal aprobada, además de los controles
  anteriores. No cambiar las banderas comerciales durante revisión.
- Antes de abrir ventas, programar y supervisar la conciliación pendiente,
  probar renovaciones, impagos, devoluciones y cancelación real controlada,
  backups restaurables en una base aparte y concurrencia en PostgreSQL.

### Recuperación automática sin otra bandeja de soporte (P0)

Soporte sigue a cargo del equipo de AR Engineering LLC por el correo aprobado.
La integración alternativa de correo transaccional Resend utiliza HTTPS y
el remitente técnico `notificaciones@cuentas.ignicionhvacr.com` (no requiere
crear una bandeja para recibir correo). Las respuestas van al correo de soporte.
Antes de activar:

1. Verificar el subdominio `cuentas.ignicionhvacr.com` con DNS de envío (SPF/DKIM)
   sin modificar los registros actuales de la web ni habilitar recepción.
   Desactivar seguimiento de apertura y clicks para seguridad de recuperación.
2. Crear una clave **sending access** restringida al dominio verificado. Guardarla
   en Render, no en GitHub, chats ni código.
3. Configurar `DJANGO_EMAIL_BACKEND=accounts.email_backend.ResendEmailBackend`,
   `DJANGO_DEFAULT_FROM_EMAIL=Ignición HVAC/R <notificaciones@cuentas.ignicionhvacr.com>`,
   `IGNICION_RESEND_API_KEY` (secreto), `IGNICION_RESEND_DOMAIN_VERIFIED=1`,
   `IGNICION_RESET_EMAIL_ENABLED=1`. Solo tras la verificación real del dominio.
4. Probar recuperación con una cuenta propia no administrativa; comprobar
   entrega, uso único, expiración y que las respuestas vuelvan al soporte.
   No habilitar ventas públicas hasta completar esa prueba.

La entrega SMTP existente sigue siendo una alternativa. Ninguna de las dos
opciones se activa por defecto. No se usa el correo de soporte como credencial.
La aplicación no imprime identificadores, destinatarios ni enlaces de reset al
llamar al proveedor. GitHub Actions tiene un flujo aislado con PostgreSQL 18 para
validar concurrencia; no utiliza secretos ni datos de producción.
