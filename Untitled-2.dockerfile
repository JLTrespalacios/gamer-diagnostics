FROM python:3.12-slim AS builder
ARG UID=1000
ARG GID=1000
RUN addgroup --gid $GID appgroup && adduser --uid $UID --gid $GID --disabled-password --gecos "" appuser
WORKDIR /src
COPY requirements.txt .
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --upgrade pip setuptools wheel && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt
COPY . .

FROM python:3.12-slim AS runtime
ARG UID=1000
ARG GID=1000
RUN addgroup --gid $GID appgroup && adduser --uid $UID --gid $GID --disabled-password --gecos "" appuser
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /src /app
ENV PATH="/opt/venv/bin:$PATH"
EXPOSE 50