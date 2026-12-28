# Square: diagnóstico Sandbox y reconciliación Pro

## Prueba privada

Con el administrador, abrir `/billing/square/sandbox/` y pulsar Actualizar estado.
Si la suscripción se desactivó, se consultan sus eventos y se muestran únicamente
los códigos de motivo (no los detalles con datos del cliente). Una fecha facturada
no constituye un pago. El resultado de Sandbox jamás concede Pro.

## Reconciliación real (apagada por defecto)

Solo opera con `SQUARE_PRO_SYNC_ENABLED=1`, las tres variables de producción
`SQUARE_PRO_ACCESS_TOKEN`, `SQUARE_PRO_LOCATION_ID`, `SQUARE_PRO_PLAN_VARIATION_ID`,
y las tres variables existentes de autenticación del webhook
`SQUARE_WEBHOOK_SIGNATURE_KEY`, `SQUARE_WEBHOOK_NOTIFICATION_URL`, `SQUARE_MERCHANT_ID`.
No reutilizar los valores Sandbox en producción. Guardar los secretos únicamente en Render.

La aplicación debe contar previamente con una vinculación de confianza entre el
usuario autenticado y el identificador de cliente y suscripción de Square.
El webhook no crea esa vinculación ni busca usuarios por correo. Los eventos de
suscripción o factura registrados disparan consultas GET a producción para verificar
el estado actual, propietario, sucursal, variación, factura más reciente y pago
completo de exactamente 29 USD. El último día del periodo facturado es inclusivo;
la fecha final local de acceso es exclusiva. El acceso vence aunque no llegue un
evento de renovación. Cancelaciones, desactivaciones y facturas no pagadas o
reembolsadas de ese periodo suspenden Pro. Los errores de consulta devuelven 503
y revierten el registro de recepción para que Square pueda reintentar.
No se almacenan detalles de pago ni datos de tarjeta.

Eventos a configurar (solo cuando se autorice la prueba real):
subscription.created, subscription.updated, invoice.published, invoice.payment_made,
invoice.updated, invoice.refunded, invoice.canceled, invoice.scheduled_charge_failed.
No activar todavía. No registrar el webhook de Sandbox en la ruta productiva.

## Requisitos pendientes de lanzamiento

- Implementar checkout autenticado y creación/vinculación idempotente de suscripción.
- Comprobar que el plan local vigente es mensual, código mensual y precio 29 USD.
- Añadir reconciliación periódica de suscripciones vinculadas para cubrir eventos perdidos.
- Configurar credenciales y webhooks de producción, y límites comerciales de IA ya existentes.
- Verificar compra, cobro, renovación, impago, cancelación y reembolso con una prueba
  controlada y explícitamente autorizada. La prueba unitaria no es un cobro real.
- Mantener herramientas gratuitas y mentorías independientes del estado de la suscripción.
