FROM python:3.12-slim

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUNBUFFERED=1 \
    MELTANO_SYS_DIR_ROOT=/opt/meltano \
    MELTANO_SEND_ANONYMOUS_USAGE_STATS=false \
    DBT_SEND_ANONYMOUS_USAGE_STATS=false

# Every package a team may use is installed here.
RUN pip install \
    meltano==4.4.1 \
    dbt-duckdb==1.11.1 \
    duckdb==2.0.1 \
    polars==2.2.0 \
    pandas==3.1.2 \
    pyarrow==26.0.1

# Meltano's plugins live in the image (MELTANO_SYS_DIR_ROOT), not in the mounted repo.
COPY meltano.yml /opt/meltano-project/meltano.yml
RUN cd /opt/meltano-project && meltano install

WORKDIR /work
