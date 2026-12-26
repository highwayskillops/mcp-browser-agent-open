FROM node:24.22.3-trixie-slim@sha256:4d00acb4bcc42c454c4eb801526f7ad7f772ea3bd4fd168c5cc2e384abcbb9d4 AS build
WORKDIR /build
COPY package.json package-lock.json tsconfig.json ./
RUN --mount=type=secret,id=proxy_ca \
    if [ -f /run/secrets/proxy_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/proxy_ca; fi; \
    npm ci --ignore-scripts --no-audit
COPY src ./src
RUN npm run lint && npm run build

FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends chromium openssl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 12001 fixture && useradd -u 12001 -g fixture fixture
WORKDIR /app
COPY --from=build /usr/local/bin/node /usr/local/bin/node
COPY --from=build /usr/local/LICENSE /usr/local/LICENSE.node
COPY --from=build /build/dist ./dist
COPY --chmod=0644 package.json ./
ENV HOME=/tmp
USER 12001:12001
ENTRYPOINT ["node"]
CMD ["dist/main.js"]
