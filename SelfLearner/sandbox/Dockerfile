# ==============================================================================
# SelfLearner Isolated Code Execution Sandbox (Python 3.11)
# ==============================================================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SANDBOX_TIMEOUT_DEFAULT=30

WORKDIR /sandbox

# Install minimal execution utilities
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash \
    coreutils \
    && rm -rf /var/lib/apt/lists/*

# Install sandbox runner dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Create an unprivileged user without sudo rights
RUN groupadd -g 2000 sandboxgroup && \
    useradd -u 2000 -g sandboxgroup -s /bin/bash -m sandboxuser

# Create isolated workspace directory
RUN mkdir -p /sandbox/workspace && \
    chown -R sandboxuser:sandboxgroup /sandbox

COPY runner.py /sandbox/runner.py
RUN chmod +x /sandbox/runner.py

USER sandboxuser
WORKDIR /sandbox/workspace

# Default entrypoint executes through runner harness
ENTRYPOINT ["python", "/sandbox/runner.py"]
CMD ["--help"]
