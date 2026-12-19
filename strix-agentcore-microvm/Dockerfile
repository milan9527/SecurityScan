# Build the current Strix sandbox first, using strix-src as its build context.
ARG SANDBOX_IMAGE=strix-sandbox:microvm
FROM ${SANDBOX_IMAGE}
USER root
RUN getcap -r /usr/bin /usr/local/bin 2>/dev/null | cut -d ' ' -f1 | xargs -r -n1 setcap -r
COPY --from=ghcr.io/astral-sh/uv:0.12.1 /uv /usr/local/bin/uv
WORKDIR /opt/strix
COPY strix-src/pyproject.toml strix-src/uv.lock strix-src/README.md ./
COPY strix-src/strix ./strix
COPY strix-src/tests/test_context_budget.py ./tests/test_context_budget.py
COPY strix-src/scripts/tui_sidecar_hook.py ./scripts/tui_sidecar_hook.py
COPY strix_bedrock_params.patch strix_context_budget.patch /tmp/strix-patches/
COPY scripts/apply-strix-patches.sh /tmp/strix-patches/scripts/
RUN bash /tmp/strix-patches/scripts/apply-strix-patches.sh /opt/strix
RUN UV_PROJECT_ENVIRONMENT=/opt/strix/.venv uv sync --frozen --no-dev && \
    uv pip install --python /opt/strix/.venv/bin/python psutil==7.0.0
COPY strix-agentcore-microvm/*.py /opt/adapter/
COPY strix-agentcore-microvm/entrypoint.sh /opt/adapter/entrypoint.sh
RUN chmod +x /opt/adapter/entrypoint.sh && mkdir -p /workspace && chown pentester:pentester /workspace
ENV STRIX_RUNTIME_BACKEND=agentcore_microvm
USER pentester
WORKDIR /workspace
EXPOSE 8080
ENTRYPOINT ["/opt/adapter/entrypoint.sh"]
