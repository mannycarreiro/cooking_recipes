FROM python:3-slim AS build
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /usr/src/mkdocs
# Install first so this layer stays cached until requirements.txt changes
COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --system -r requirements.txt
COPY mkdocs.yml ./
COPY docs docs
COPY hooks hooks
COPY overrides overrides
# Hide Material's end-of-life notice (Zensical migration: zensical branch)
RUN NO_MKDOCS_2_WARNING=1 mkdocs build

FROM nginx:stable
RUN rm -rf /etc/localtime && \
    ln -s /usr/share/zoneinfo/America/Toronto /etc/localtime
WORKDIR /usr/share/nginx/html
COPY --from=build /usr/src/mkdocs/site .
