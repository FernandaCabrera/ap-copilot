# AP Copilot: procesamiento de facturas con agentes en Microsoft Copilot Studio

[English](README.md) · [![CI](https://github.com/FernandaCabrera/ap-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/FernandaCabrera/ap-copilot/actions/workflows/ci.yml)

**AP Copilot reduce la digitación y revisión de facturas de proveedores de minutos a segundos. Una persona sigue aprobando cada excepción.**

Las facturas de proveedores llegan por correo. Alguien las digita, las compara con la orden de compra y persigue aprobaciones. Es lento, y se cuelan errores como precios distintos o pagos duplicados. AP Copilot es un conjunto de agentes de IA construido en **Microsoft Copilot Studio** que:

1. **Extrae** los datos de la factura en PDF.
2. **Valida** contra el ERP mediante un **servidor MCP** propio. Revisa el estado del proveedor, los duplicados, el three-way match (precio ±2% de la OC y cantidad no mayor a la recibida), el GST y los totales. En entregas parciales también verifica que todas las facturas de una línea de la OC, sumadas, nunca cobren más de lo recibido.
3. **Explica** cada excepción en lenguaje simple y **redacta el correo** al proveedor.
4. **Marca para aprobación humana** toda factura con excepción o con total sobre 5.000. Nunca registra, aprueba ni envía nada por su cuenta.

> Estado: funciona de punta a punta en Copilot Studio (extrae → valida por MCP → explica → borrador de correo al proveedor). Construido mientras preparo la certificación Microsoft **AB-620 AI Agent Builder**. Todos los datos son ficticios.

## Demo

El agente se llama **Loco** (en los primeros borradores y pruebas se llamaba Alice). En el chat de prueba de Copilot Studio se adjunta una factura PDF y se escribe "Process this invoice."

| Factura | Caso | Respuesta de Loco |
|---|---|---|
| `INV_01_SUP-003.pdf` | Factura correcta | **MATCHED**, se puede registrar, no necesita aprobación |
| `INV_02_SUP-011.pdf` | Precio 12% sobre la OC | **EXCEPTION · PRICE_VARIANCE**: AUD 504,00 contra 450,00 en la OC, AUD 59,40 de más con GST, necesita aprobación y redacta el correo pidiendo nota de crédito |
| `INV_03_SUP-001.pdf` | Factura ya pagada | **EXCEPTION · DUPLICATE_INVOICE**: evita pagar dos veces CAD 12.600 |

**Video de la demo:** [ver en Google Drive](https://drive.google.com/drive/folders/1kgHzbO9BCkWNUOrSSj_62XZ_KaAxi1R0?usp=drive_link) (INV_01 correcta y luego INV_02 con precio inflado y el correo al proveedor).

Respuestas completas y el correo: [docs/test-results.md](docs/test-results.md) (en inglés). Capturas:

| Correcta | Precio inflado | Correo al proveedor | Duplicada |
|---|---|---|---|
| ![Correcta](docs/screenshots/01-matched.png) | ![Precio inflado](docs/screenshots/02-price-variance.png) | ![Correo al proveedor](docs/screenshots/03-supplier-email.png) | ![Duplicada](docs/screenshots/04-duplicate.png) |

![Página Build del agente: instrucciones, skills, herramienta AP ERP y política](docs/screenshots/06-skills.png)

![Servidor MCP corriendo en Azure Container Apps (Canada Central)](docs/screenshots/08-azure-container-app.png)

## Arquitectura

Diagrama completo en [docs/architecture.md](docs/architecture.md).

- **Loco (orquestador):** usa orquestación generativa y tiene como conocimiento la política de cuentas por pagar (PDF).
- **Skill Extractor:** lee la factura en PDF y devuelve JSON estructurado.
- **Herramienta AP ERP (MCP):** conecta con el servidor MCP en Azure: `search_supplier`, `get_purchase_order`, `find_previous_invoices` y `validate_invoice`.
- **Skill Communication:** redacta borradores de correo al proveedor y nunca los envía.

**Decisiones de diseño**
- **El modelo lee y el código decide.** La IA extrae y explica. Las reglas de dinero son código determinístico con pruebas, así que la misma factura siempre recibe la misma respuesta.
- **Persona en el circuito.** El agente nunca registra, aprueba ni envía correos por su cuenta.
- **Falla segura.** Si las herramientas del ERP fallan, dice que la factura no está lista para registrar en vez de adivinar.
- **Especialistas.** Extracción y comunicación son skills separadas, cada una con una sola tarea, y la validación es un servidor MCP aparte. Así cada parte es más fácil de probar y mejorar.
- **ALM desde el inicio.** Todo vive en una solución con variables de entorno y pasa de Dev a Test con un pipeline.

## Avance

- [x] Entorno Dev con Dataverse y la solución `AP Copilot` (prefijo de publisher `fcr`)
- [x] Agente orquestador (Loco) con instrucciones y anclado a la política de cuentas por pagar
- [x] Skill Extractor: lee una factura PDF y devuelve JSON estructurado
- [x] Servidor MCP: 4 herramientas, API key, 37 pruebas e imagen de contenedor generada por CI
- [x] Servidor MCP desplegado en Azure Container Apps y conectado a Loco como herramienta AP ERP
- [x] Skill Communication: borradores de correo al proveedor
- [x] Pruebas de punta a punta: correcta, precio inflado + correo, duplicada ([resultados](docs/test-results.md))
- [ ] Flujo de aprobación en Teams y tabla de auditoría en Dataverse
- [ ] Evaluación con las 30 facturas de prueba en Copilot Studio
- [ ] Exportar la solución y moverla de Dev a Test con un pipeline

## Limitaciones

- **Prueba sin publicar.** El agente corre en una prueba de Copilot Studio, que no permite publicar. Se prueba en el chat de prueba (Preview), no en Teams ni en un sitio web.
- **Skills en vez de agentes conectados.** Los agentes conectados deben estar publicados, así que el Extractor y Communication son skills dentro de Loco.
- **Aún sin flujo de aprobación.** Loco marca las facturas que necesitan aprobación, pero no inicia una aprobación en Teams ni escribe en Dataverse. En una prueba dijo que el flujo había empezado; las instrucciones v2 lo prohíben y en la nueva prueba dice "No approval flow is connected yet, so no approval has been started."
- **Arranque en frío.** El servidor escala a cero para ser gratis; la primera llamada después de un rato sin uso tarda unos 30 segundos.
- **Datos ficticios.** Proveedores, órdenes de compra y facturas salen de `scripts/generate_data.py`. El ERP es un set de datos pequeño en memoria, no un ERP real.
- **Evaluación manual por ahora.** Se revisaron 3 casos a mano; la evaluación de 30 casos en Copilot Studio es el siguiente paso. Las reglas de validación tienen 37 pruebas automáticas.

## Contenido del repositorio

| Carpeta | Contenido |
|---|---|
| `data/` | Datos ficticios: 15 proveedores (CA, NZ, AU), 40 órdenes de compra, historial de facturas, **30 facturas PDF**, política de cuentas por pagar, casos de prueba y set de evaluación para Copilot Studio |
| `scripts/generate_data.py` | Regenera todos los datos de forma reproducible |
| `mcp-server/` | Servidor MCP en Python (MCP SDK v2, Streamable HTTP) con 4 herramientas, API key y pruebas |
| `Dockerfile` · `.github/workflows/ci.yml` | Imagen de contenedor del servidor MCP. CI corre las pruebas y publica la imagen en GitHub Container Registry |
| `copilot-studio/` | [Instrucciones de Loco, las skills y la configuración de AP ERP](copilot-studio/agent-instructions.md); aquí irá la solución exportada |
| `docs/` | [Arquitectura](docs/architecture.md), [resultados de pruebas](docs/test-results.md), [guía de Azure](docs/deploy-azure.md), [capturas](docs/screenshots/) |

## Datos de prueba

18 facturas correctas (4 requieren aprobación por monto), 4 con precio fuera de tolerancia, 3 con cantidad mayor a la recibida, 2 duplicadas, 2 de proveedor inactivo y 1 sin orden de compra. Detalle en `data/test_cases.csv`.

## Ejecutar el servidor MCP

```bash
cd mcp-server
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest          # 37 pruebas: las 30 facturas dan el resultado esperado
ap-mcp          # http://127.0.0.1:8000/mcp
```

Con Docker, desde la raíz del repositorio: `docker build -t ap-copilot-mcp .` y luego `docker run -p 8000:8000 -e AP_API_KEY=cambia-esto ap-copilot-mcp`.

## Desplegar en Azure Container Apps

CI publica la imagen en `ghcr.io/fernandacabrera/ap-copilot-mcp:latest`. El servidor corre en el plan Consumption de Container Apps con escala a cero, así que queda dentro del uso gratis mensual. Los comandos para Azure Cloud Shell están en [docs/deploy-azure.md](docs/deploy-azure.md).

## Conectarlo a Copilot Studio

En el agente, entra a **Herramientas → Agregar herramienta → Nueva herramienta → Model Context Protocol**. Ingresa el nombre, la descripción y la URL `https://<tu-app>/mcp`. Elige autenticación por **API key** con el header `x-api-key`. Créala dentro de la solución y guarda el agente. Si el catálogo dice "Couldn't load connectors", entra una vez a Power Automate con la misma usuaria (make.powerautomate.com → Get started).

## Autora

**Fernanda Cabrera**, AI agent builder en Microsoft Copilot Studio y Power Platform. Tengo experiencia en inventario, SAP y Power BI en Canadá y Nueva Zelanda.
[Upwork](https://www.upwork.com/freelancers/~01d97c7f4fbf2af21f) · [GitHub](https://github.com/FernandaCabrera)
