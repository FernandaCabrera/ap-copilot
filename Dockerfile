# AP Copilot MCP server (mock ERP) - build from the repo root:
#   docker build -t ap-copilot-mcp .
#   docker run -p 8000:8000 -e AP_API_KEY=change-me ap-copilot-mcp
FROM python:3.12-slim
WORKDIR /app
COPY mcp-server/pyproject.toml mcp-server/
COPY mcp-server/src mcp-server/src
RUN pip install --no-cache-dir ./mcp-server
COPY data /app/data
ENV AP_DATA_DIR=/app/data HOST=0.0.0.0 PORT=8000 PYTHONUNBUFFERED=1
EXPOSE 8000
RUN useradd --create-home --uid 10001 app
USER app
CMD ["ap-mcp"]
