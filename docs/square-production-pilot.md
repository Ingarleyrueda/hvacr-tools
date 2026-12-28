# Piloto de producción de Ignición Pro

El piloto está apagado por defecto. Su pantalla privada es
`https://ignicionhvacr.com/billing/square/pilot/`, solo accesible por el
administrador activo cuyo nombre coincide con `FDLV_AI_PILOT_USERNAME`.
No existe un enlace público de compra. El piloto no ejecuta CreatePayment,
no almacena tarjetas y no cobra al crear el enlace.

## Configuración antes de habilitar (Render)

- `SQUARE_PRO_ACCESS_TOKEN`: token privado de producción, no Sandbox.
- `SQUARE_PRO_LOCATION_ID`: sucursal del comercio en producción.
- `SQUARE_PRO_PLAN_VARIATION_ID`: variación mensual de producción.
- `SQUARE_MERCHANT_ID`: comercio asociado a la sucursal.
- `SQUARE_PRO_SYNC_ENABLED=1`: habilitar reconciliación de enlaces verificados.
- `SQUARE_PRO_PILOT_ENABLED=1`: habilitar página privada.
- Para recibir webhooks automáticamente, registrar la URL exacta
  `https://ignicionhvacr.com/billing/square/webhook/` en la app de producción,
  configurar `SQUARE_WEBHOOK_NOTIFICATION_URL` y `SQUARE_WEBHOOK_SIGNATURE_KEY`
  de producción y los eventos indicados en square-pro-reconciliation.md.
  Sin webhook, la primera prueba y actualización son manuales mediante el botón
  Verificar. No configurar eventos Sandbox en esa URL.

No compartir tokens o claves de firma en conversaciones, archivos o GitHub.

## Prueba controlada

Crear un enlace solo después de aprobar las condiciones recurrentes del piloto.
El pago se inicia únicamente al completar la pantalla externa de Square.
La aplicación verifica comercio, sucursal y variación USD 29/mes indefinida antes
de crear un enlace único con clave idempotente durable. Si hay un timeout,
reintentar el mismo intento. No compartir el enlace. Si se paga, no pagar otra vez.

Verificar desde Ignición: deben coincidir la orden del enlace, el pago inicial,
el cliente, la variación, la única suscripción activa y la factura de esa misma
orden. Es intencionalmente estricto; si Square usa una orden diferente para
la factura, la verificación se detendrá y no activará una membresía. Revisar
los identificadores en Square antes de modificar esta condición. El piloto no
cancela o reembolsa automáticamente; para evitar renovaciones, cancelar en
Square Dashboard después de confirmar el primer pago y consultar el estado.
Desactivar el piloto no cancela un contrato existente ni invalida un enlace externo.

El administrador ya tiene acceso a IA por sus permisos. La prueba de facturación
verifica un registro de suscripción vigente separado, no desbloqueo de IA para
usuarios normales. La activación comercial de IA y el checkout público
permanecen para otra fase (incluidas reconciliación periódica y pruebas reales).

El checkout alojado en Sandbox se mantiene como vista previa: no demuestra
pagos recurrentes. No usar tarjetas reales allí.
