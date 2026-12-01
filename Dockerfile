# ==============================================================================
# Estágio 1: Builder — instala dependências Python em um virtualenv isolado
# ==============================================================================
FROM python:3.13-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt


# ==============================================================================
# Estágio 2: Runtime — imagem final enxuta e segura (non-root)
# ==============================================================================
FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN addgroup --system --gid 1000 appgroup && \
    adduser --system --uid 1000 --ingroup appgroup appuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv

COPY --chown=1000:1000 manage.py docker-entrypoint.sh ./
COPY --chown=1000:1000 taskflow/ ./taskflow/
COPY --chown=1000:1000 tasks/ ./tasks/

RUN chmod +x /app/docker-entrypoint.sh && \
    mkdir -p /app/staticfiles && \
    chown -R 1000:1000 /app

USER 1000:1000

RUN DJANGO_DEBUG=False python manage.py collectstatic --noinput

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; req = urllib.request.Request('http://127.0.0.1:8000/health/', headers={'Host': 'localhost'}); urllib.request.urlopen(req, timeout=3)" || exit 1

ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["gunicorn", "taskflow.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-", "--error-logfile", "-"]
