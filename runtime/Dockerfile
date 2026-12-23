FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS base
RUN groupadd -g 10001 session && useradd -u 10001 -g session -m session
ENV HOME=/home/session
WORKDIR /opt/runtime
ENTRYPOINT ["python3", "-IB", "/opt/runtime/session.py"]

FROM base AS viewer
RUN apt-get update && apt-get install -y --no-install-recommends \
        apache2-utils nginx novnc websockify python3 \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -o session -g session -m 0700 /data/auth /data/rfb
COPY --chmod=0644 runtime/nginx.conf runtime/session.py ./
USER 10001:10001
CMD ["viewer"]

FROM base AS browser
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates chromium fonts-liberation openbox python3 \
        tigervnc-standalone-server x11-utils \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -o session -g session -m 0700 /data/profile /data/rfb
ENV DISPLAY=:1
COPY --chmod=0644 tests/fixtures/profile-counter/* /opt/profile-counter/
RUN chmod 0755 /opt/profile-counter
COPY --chmod=0644 runtime/session.py ./
USER 10001:10001
CMD ["browser"]
