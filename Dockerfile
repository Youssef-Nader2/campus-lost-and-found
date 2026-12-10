FROM python:3.12.16-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS dependencies

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
COPY requirements.lock ./requirements.lock
RUN python -m pip install --prefix=/install --require-hashes -r requirements.lock

FROM python:3.12.16-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS runtime

# MALLOC_*: return freed image buffers to the OS. With glibc defaults, decoding
# 16 MP photos across many worker threads kept growing (measured 1644 MiB after
# 20 decodes); with these settings the peak stayed near 510 MiB.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app \
    LOCAL_STORAGE_DIR=/data/photos \
    MALLOC_ARENA_MAX=2 \
    MALLOC_MMAP_THRESHOLD_=1048576

WORKDIR /app
COPY --from=dependencies /install/ /usr/local/
RUN groupadd --gid 10001 campus \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin campus \
    && install -d --owner 10001 --group 10001 --mode 0750 /data/photos
COPY --chown=10001:10001 app/ /app/app/
COPY --chown=10001:10001 migrations/ /app/migrations/
COPY --chown=10001:10001 alembic.ini /app/alembic.ini

USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]

FROM runtime AS test
USER root
COPY requirements-dev.lock /tmp/requirements-dev.lock
RUN python -m pip install --require-hashes -r /tmp/requirements-dev.lock
COPY --chown=10001:10001 tests/ /app/tests/
USER 10001:10001
CMD ["pytest", "-q", "-p", "no:cacheprovider", "tests/unit", "tests/integration"]
