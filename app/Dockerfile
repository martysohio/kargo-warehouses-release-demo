FROM python:3.13-alpine

ARG APP_VERSION=unknown
ARG GIT_SHA=unknown
ENV APP_VERSION=${APP_VERSION} \
    GIT_SHA=${GIT_SHA} \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY . /app

USER 65534
EXPOSE 8080
CMD ["python", "/app/server.py"]
