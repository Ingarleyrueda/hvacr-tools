# Fase 3: Asistentes de la mentoría
Cuatro asistentes disponibles para usuarios con acceso activo: mentor empresarial, documentación de diagnóstico, simulador de objeciones y borradores de procedimientos.
La guía local es una plantilla estructurada según el tema, no realiza interpretación del texto ni simula IA. Las consultas son privadas por cuenta; se pueden copiar y eliminar.
La generación externa requiere consentimiento por consulta. El coach puede incluir las dos áreas de menor puntuación del último Termómetro, sin enviar nombre, empresa o cifras financieras. No incluir datos sensibles.

## Activación opcional de IA (no activada por defecto)
1. Conectar exclusivamente el PostgreSQL beta mediante DATABASE_URL; la IA queda bloqueada si utiliza SQLite.
2. Crear un proyecto de API separado, revisar precios y configurar límites/alertas de facturación. La API se factura separadamente de ChatGPT.
3. En Environment del servicio beta, establecer OPENAI_API_KEY (secreto privado), FDLV_AI_MODEL (identificador de modelo disponible y autorizado en el proyecto) y FDLV_AI_ENABLED=1 solo después de la aprobación de costos.
4. Guardar y desplegar el servicio de prueba. No publicar claves en GitHub ni chat. Configurar FDLV_AI_ENABLED=0 para detener llamadas nuevas.
La integración usa Responses API, sin herramientas, store=false, máximo 900 tokens de salida y timeout de 35 segundos. El proveedor puede conservar datos según su política; store=false no equivale a cero retención. Limita intentos (incluso fallidos) a 3 por usuario/día, 25 globales/día y 200 globales/mes, contando sobre PostgreSQL con transacciones. No es un límite monetario garantizado; revisar costes del modelo y del proyecto. El almacenamiento local gratuito sigue siendo temporal hasta que la base se conecte.
Pruebas automáticas con proveedor simulado; no se han realizado llamadas de pago.
