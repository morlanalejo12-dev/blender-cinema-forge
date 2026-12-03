# Headless Blender + ffmpeg for renders, CI and the devcontainer.
# Blender comes from download.blender.org and is checked against the official sha256.
FROM ubuntu:24.04

ARG BLENDER_VERSION=5.2.2
ARG BLENDER_SERIES=5.2
ARG BLENDER_SHA256=84098912789dc450e95697c4184fb8a90acbe5111c2ba4aede3fecb57806a168

ENV DEBIAN_FRONTEND=noninteractive \
    BLENDER_MCP_SAFE_MODE=1 \
    PATH="/opt/blender:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl xz-utils ffmpeg python3 python3-pip git make \
        libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libgl1 libegl1 \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSLo /tmp/blender.tar.xz \
        "https://download.blender.org/release/Blender${BLENDER_SERIES}/blender-${BLENDER_VERSION}-linux-x64.tar.xz" \
    && echo "${BLENDER_SHA256}  /tmp/blender.tar.xz" | sha256sum -c - \
    && mkdir -p /opt/blender \
    && tar -xJf /tmp/blender.tar.xz -C /opt/blender --strip-components=1 \
    && rm /tmp/blender.tar.xz \
    && blender --version

# uv from its GitHub release, checked against the sha256 published next to it.
ARG UV_VERSION=0.12.19
ARG UV_SHA256=23bf5552d220e0842b65c862097b2ebaeba0064b74eda5e565e77fd25969d8c8
RUN curl -fsSLo /tmp/uv.tar.gz \
        "https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/uv-x86_64-unknown-linux-gnu.tar.gz" \
    && echo "${UV_SHA256}  /tmp/uv.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/uv.tar.gz -C /usr/local/bin --strip-components=1 \
    && rm /tmp/uv.tar.gz \
    && uv --version

WORKDIR /work
COPY . /work
CMD ["bash", ".claude/skills/blender-cinema/scripts/selfcheck.sh"]
