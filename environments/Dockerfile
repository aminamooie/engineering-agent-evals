# The image followup/container.py runs model-written Python in: build it as engevals-python:1 with container.build, or
# `docker build -t engevals-python:1 followup/container`, which needs the network. A run never pulls (--pull never).
# Pin the base by its digest when building (FROM python:3.14-slim@sha256:<digest>) and record the built image's id,
# container.image_id(), with the study's results.
FROM python@sha256:03d49e06b761277805c529646a538515c22d7b1e2240fc62b704b0e027a2ae2e

# timeout (coreutils) and sh (dash) come with the base; nothing else is installed from Debian. User and group 10001 have
# no login shell and no home.
RUN set -eux; \
    groupadd --gid 10001 engevals; \
    useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin --no-log-init engevals; \
    command -v timeout; \
    command -v sh

# The versions the repository's pylock.toml pins.
RUN pip install --no-cache-dir numpy==2.5.5 scipy==1.18.1

# The base image may name its release-signing key's fingerprint in GPG_KEY: public, but named like a secret. Emptied,
# so that the probe, which reports every non-empty variable named like a secret, finds none.
ENV GPG_KEY=

USER 10001:10001
WORKDIR /work
