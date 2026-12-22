# SPDX-FileCopyrightText: Copyright (C) 2026 l.khiati
#
# SPDX-License-Identifier: MPL-2.0

# The collector alone: one static binary, no shell, no library.
# Build from the root of the repository: docker build -f container/Dockerfile --platform linux/arm64 .
FROM --platform=$BUILDPLATFORM rust:1.92-alpine AS build
RUN apk add --no-cache musl-dev && rustup target add aarch64-unknown-linux-musl
WORKDIR /src
COPY collector/ .
RUN cargo test --locked && cargo build --release --locked --target aarch64-unknown-linux-musl

FROM scratch
LABEL org.opencontainers.image.source="https://github.com/laulau/system-monitor-brick" \
      org.opencontainers.image.licenses="MPL-2.0"
COPY --from=build /src/target/aarch64-unknown-linux-musl/release/sysmon-collector /sysmon-collector
USER 1000:1000
ENTRYPOINT ["/sysmon-collector"]
