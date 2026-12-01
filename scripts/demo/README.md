# Demo GIF

`assets/demo.gif` is recorded with [VHS](https://github.com/charmbracelet/vhs) against a running Dragoman, so every answer in it is real.

```sh
docker compose up -d
cd scripts/demo
docker run --rm --network host -e T=<API_TOKEN> -e P=8090 -v "$PWD":/vhs ghcr.io/charmbracelet/vhs:v0.10.0 demo.tape
mv demo.gif ../../assets/demo.gif
```

The VHS image has no `curl`; add it with a two-line Dockerfile (`FROM ghcr.io/charmbracelet/vhs:v0.10.0` then `RUN apt-get update --allow-releaseinfo-change && apt-get install -y curl`).
