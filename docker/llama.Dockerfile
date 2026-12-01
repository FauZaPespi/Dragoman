# llama.cpp's llama-server compiled from source (no Ollama). GGML_NATIVE tunes it for the build CPU:
# fastest on this machine; set --build-arg NATIVE=OFF for a portable image.
FROM debian:bookworm-slim AS build
ARG LLAMA_TAG=v1.1.0
ARG NATIVE=ON
RUN apt-get update && apt-get install -y --no-install-recommends git cmake build-essential ca-certificates libgomp1 \
 && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch ${LLAMA_TAG} https://github.com/ggml-org/llama.cpp /src
WORKDIR /src
RUN cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=${NATIVE} -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DBUILD_SHARED_LIBS=OFF \
 && cmake --build build --target llama-server llama-bench -j 6

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 curl ca-certificates && rm -rf /var/lib/apt/lists/* \
 && useradd -r -u 10001 llm
COPY --from=build /src/build/bin/llama-server /src/build/bin/llama-bench /usr/local/bin/
USER llm
EXPOSE 8080
ENTRYPOINT ["llama-server"]
