# AP Copilot: procesamiento de facturas con agentes en Microsoft Copilot Studio

[English](README.md) · [![CI](https://github.com/FernandaCabrera/ap-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/FernandaCabrera/ap-copilot/actions/workflows/ci.yml)

**AP Copilot reduce la digitación y revisión de facturas de proveedores de minutos a segundos. Una persona sigue aprobando cada excepción.**

Las facturas de proveedores llegan por correo. Alguien las digita, las compara con la orden de compra y persigue aprobaciones. Es lento, y se cuelan errores como precios distintos o pagos duplicados. AP Copilot es un conjunto de agentes de IA construido en **Microsoft Copilot Studio** que:

1. **Extrae** los datos de la factura en PDF.
2. **Valida** contra el ERP mediante un **servidor MCP** propio. Revisa el estado del proveedor, los duplicados, el three-way match (precio ±2% de la OC y cantidad no mayor a la recibida), el GST y los totales.
3. **Explica** cada excepción en lenguaje simple y **redacta el correo** al proveedor.
4. **Pide aprobación humana** en Teams cuando hay excepción o el total supera 5.000.

> Estado: en construcción, paso a paso, mientras preparo la certificación Microsoft **AB-620 AI Agent Builder**. Todos los datos son ficticios.

## Arquitectura

Mira el diagrama en el [README en inglés](README.md#architecture).

- **AP Copilot (orquestador):** usa orquestación generativa y tiene como conocimiento la política de cuentas por pagar.
- **Extractor:** lee la factura en PDF y devuelve JSON estructurado.
- **Validador:** usa las herramientas del servidor MCP: `search_supplier`, `get_purchase_order`, `find_previous_invoices` y `validate_invoice`.
- **Comunicación:** redacta borradores de correo y nunca los envía solo.
- **Flujo de agente:** pide la aprobación en Teams y registra el estado y la bitácora en Dataverse.

**Decisiones de diseño**
- **El modelo lee y el código decide.** La IA extrae y explica. Las reglas de dinero son código determinístico con pruebas, así que la misma factura siempre recibe la misma respuesta.
- **Persona en el circuito.** El agente nunca registra ni aprueba solo cuando hay una excepción o un monto alto.
- **Especialistas.** Extracción, validación y comunicación son especialistas separados, cada uno con una sola tarea, así es más fácil probarlos y mejorarlos. Mientras el agente usa la prueba de Copilot Studio se construyen como skills dentro del orquestador, porque los agentes conectados deben estar publicados.
- **ALM desde el inicio.** Todo vive en una solución con variables de entorno y pasa de Dev a Test con un pipeline.

## Avance

- [x] Entorno Dev con Dataverse y la solución `AP Copilot` (prefijo de publisher `fcr`)
- [x] Agente orquestador con instrucciones y anclado a la política de cuentas por pagar
- [x] Extractor: lee una factura PDF y devuelve JSON estructurado
- [x] Servidor MCP: 4 herramientas, API key, 34 pruebas e imagen de contenedor generada por CI
- [ ] Desplegar el servidor MCP en Azure Container Apps y conectarlo como herramientas del Validador
- [ ] Comunicación: borradores de correo al proveedor
- [ ] Flujo de aprobación en Teams y tabla de auditoría en Dataverse
- [ ] Evaluación con las 30 facturas de prueba
- [ ] Exportar la solución y moverla de Dev a Test con un pipeline

## Contenido del repositorio

| Carpeta | Contenido |
|---|---|
| `data/` | Datos ficticios: 15 proveedores (CA, NZ, AU), 40 órdenes de compra, historial de facturas, **30 facturas PDF**, política de cuentas por pagar, casos de prueba y set de evaluación para Copilot Studio |
| `scripts/generate_data.py` | Regenera todos los datos de forma reproducible |
| `mcp-server/` | Servidor MCP en Python (MCP SDK v2, Streamable HTTP) con 4 herramientas, API key y pruebas |
| `Dockerfile` · `.github/workflows/ci.yml` | Imagen de contenedor del servidor MCP. CI corre las pruebas y publica la imagen en GitHub Container Registry |
| `copilot-studio/` | Instrucciones y prompts para pegar en Copilot Studio; aquí irá la solución exportada |
| `docs/` | [Guía de despliegue en Azure](docs/deploy-azure.md), capturas y resultados de evaluación |

## Datos de prueba

18 facturas correctas (4 requieren aprobación por monto), 4 con precio fuera de tolerancia, 3 con cantidad mayor a la recibida, 2 duplicadas, 2 de proveedor inactivo y 1 sin orden de compra. Detalle en `data/test_cases.csv`.

## Ejecutar el servidor MCP

```bash
cd mcp-server
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest          # 34 pruebas: las 30 facturas dan el resultado esperado
ap-mcp          # http://127.0.0.1:8000/mcp
```

Con Docker, desde la raíz del repositorio: `docker build -t ap-copilot-mcp .` y luego `docker run -p 8000:8000 -e AP_API_KEY=cambia-esto ap-copilot-mcp`.

## Desplegar en Azure Container Apps

CI publica la imagen en `ghcr.io/fernandacabrera/ap-copilot-mcp:latest`. El servidor corre en el plan Consumption de Container Apps con escala a cero, así que queda dentro del uso gratis mensual. Los comandos para Azure Cloud Shell están en [docs/deploy-azure.md](docs/deploy-azure.md).

## Conectarlo a Copilot Studio

En el agente, entra a **Herramientas → Agregar herramienta → Nueva herramienta → Model Context Protocol**. Ingresa el nombre, la descripción y la URL `https://<tu-app>/mcp`. Elige autenticación por **API key** con el header `x-api-key`. Créala dentro de la solución.

## Autora

**Fernanda Cabrera**, AI agent builder en Microsoft Copilot Studio y Power Platform. Tengo experiencia en inventario, SAP y Power BI en Canadá y Nueva Zelanda.
[Upwork](https://www.upwork.com/freelancers/~01d97c7f4fbf2af21f) · [GitHub](https://github.com/FernandaCabrera)
