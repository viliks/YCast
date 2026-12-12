#
# Docker Buildfile for the ycast-docker container based on alpine linux - about 41.4MB
# put dockerfile and bootstrap.sh in same directory and build or enter
# docker build -t ycast:latest https://github.com/viliks/YCast.git#:docker
#
# ==============================================================================
# Stage 1: Build Dependencies
# ==============================================================================
FROM alpine:latest AS builder

# Install build tools and python headers required to compile Pillow from source
RUN apk add --no-cache \
    python3 \
    py3-pip \
    python3-dev \
    build-base \
    jpeg-dev \
    zlib-dev \
    curl \
    tar

WORKDIR /build

# Copy the entire docker build context
COPY . /build/context

# Install packages to a target directory (/opt/ycast/packages)
# If setup.py is present, build local source. Otherwise, download from GitHub.
RUN mkdir -p /opt/ycast/packages && \
    export PYTHONDONTWRITEBYTECODE=1 && \
    pip3 install --no-cache-dir --no-compile --target=/opt/ycast/packages --break-system-packages unidecode && \
    if [ -f /build/context/setup.py ]; then \
        echo "Building from local context..." && \
        pip3 install --no-cache-dir --no-compile --target=/opt/ycast/packages --break-system-packages /build/context; \
    else \
        echo "setup.py not found in context. Downloading from GitHub master..." && \
        mkdir -p /build/download && \
        curl -L https://codeload.github.com/viliks/YCast/tar.gz/master | tar xvzC /build/download && \
        pip3 install --no-cache-dir --no-compile --target=/opt/ycast/packages --break-system-packages /build/download/YCast-master; \
    fi && \
    find /opt/ycast/packages -name "__pycache__" -type d -exec rm -rf {} + || true && \
    find /opt/ycast/packages -name "*.pyc" -delete || true

# Locate and copy bootstrap.sh to /opt/bootstrap.sh
RUN if [ -f /build/context/bootstrap.sh ]; then \
        cp /build/context/bootstrap.sh /opt/bootstrap.sh; \
    elif [ -f /build/context/docker/bootstrap.sh ]; then \
        cp /build/context/docker/bootstrap.sh /opt/bootstrap.sh; \
    else \
        curl -L https://raw.githubusercontent.com/viliks/YCast/master/docker/bootstrap.sh -o /opt/bootstrap.sh; \
    fi && \
    chmod +x /opt/bootstrap.sh

# ==============================================================================
# Stage 2: Final Minimal Runner
# ==============================================================================
FROM alpine:latest

# Install python3 runtime, runtime libraries for Pillow (jpeg and zlib), su-exec, and libcap-setcap
RUN apk add --no-cache \
    python3 \
    jpeg \
    zlib \
    su-exec \
    libcap-setcap && \
    setcap 'cap_net_bind_service=+ep' "$(readlink -f /usr/bin/python3)"

# Copy target packages and bootstrap.sh from the builder
COPY --from=builder /opt/ycast/packages /opt/ycast/packages
COPY --from=builder /opt/bootstrap.sh /opt/bootstrap.sh
RUN chmod -R a+rX /opt/ycast/packages && chmod a+rx /opt/bootstrap.sh

# Variables
# YC_VERSION version of ycast software
# YC_STATIONS path an name of the indiviudual stations.yml e.g. /ycast/stations/stations.yml
# YC_DEBUG turn ON or OFF debug output of ycast server else only start /bin/sh
# YC_PORT port ycast server listens to, e.g. 80
# YC_VAR_PATH path to the ycast var folder, e.g. /ycast/var

# Set environment variables
ENV YC_VERSION=master \
    YC_STATIONS=/opt/ycast/var/stations.yml \
    YC_DEBUG=OFF \
    YC_PORT=80 \
    YC_VAR_PATH=/opt/ycast/var \
    PUID=1000 \
    PGID=1000 \
    PYTHONPATH=/opt/ycast/packages \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

EXPOSE ${YC_PORT}/tcp

ENTRYPOINT ["/opt/bootstrap.sh"]
