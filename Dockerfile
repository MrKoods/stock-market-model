# Runs the offline demo, the record check and the tool server. Live reading needs Claude Code, which isn't included.
FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir ".[mcp]"
COPY data/sample ./data/sample
ENV SMM_ROOT=/app
RUN useradd --create-home app && mkdir state && chown app state
USER app
ENTRYPOINT ["smm"]
CMD ["demo"]
