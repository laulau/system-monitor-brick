# SPDX-FileCopyrightText: Copyright (C) 2026 l.khiati
#
# SPDX-License-Identifier: MPL-2.0

# The collector alone: one static binary, no shell, no library.
# Build from the root of the repository: docker build -f container/Dockerfile --platform linux/arm64 .
FROM --platform=$BUILDPLATFORM rust:1.92-alpine AS build
RUN apk add --no-cache musl-dev && rustup target add aarch64-unknown-linux-musl
WORKDIR /src
COPY collector/ .
# .cargo/config.toml is for cross builds. On an arm64 machine it would also apply to the
# procedural macros, which cannot be linked that way; the defaults of the image are right there.
RUN if [ "$(uname -m)" = aarch64 ]; then rm .cargo/config.toml; fi
RUN cargo test --locked && cargo build --release --locked --target aarch64-unknown-linux-musl

FROM scratch
LABEL org.opencontainers.image.source="https://github.com/laulau/system-monitor-brick" \
      org.opencontainers.image.licenses="MPL-2.0"
COPY --from=build /src/target/aarch64-unknown-linux-musl/release/sysmon-collector /sysmon-collector
USER 1000:1000
ENTRYPOINT ["/sysmon-collector"]
