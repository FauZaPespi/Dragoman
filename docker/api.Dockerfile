FROM python:3.12-slim
RUN useradd -r -u 10001 app
WORKDIR /srv
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . && rm -rf /srv/src
USER app
EXPOSE 8090
ENV DRAGOMAN_HOST=0.0.0.0
CMD ["dragoman"]
