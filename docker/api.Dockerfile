FROM python:3.11-slim
RUN useradd -r -u 10001 app
WORKDIR /srv
COPY app ./app
USER app
EXPOSE 8090
CMD ["python", "-m", "app.server"]
