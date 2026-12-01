# Put it on a server

By default Dragoman only listens on `127.0.0.1`: only programs on the same machine can reach it. That is the safest setup when your app runs next to it.

## Your app runs in Docker on the same machine

Put both on the same Docker network and call `http://api:8090` (the service name) instead of `127.0.0.1`:

```yaml
# in your app's compose file
services:
  app:
    networks: [default, dragoman]
networks:
  dragoman:
    external: true
    name: dragoman_default   # "<folder name>_default" of the Dragoman stack
```

## Your app runs on another machine

Put Dragoman behind a reverse proxy with HTTPS. The token travels in a header, and without TLS anyone on the path can read it.

**Caddy** (gets the certificate by itself):

```
translate.example.com {
    reverse_proxy 127.0.0.1:8090 {
        transport http {
            read_timeout 20m
        }
    }
}
```

**nginx:**

```nginx
location / {
    proxy_pass http://127.0.0.1:8090;
    proxy_read_timeout 20m;   # translations take minutes
    client_max_body_size 512k;
}
```

The long read timeout matters: without it the proxy cuts long translations at 60 seconds.

## Sizing

| | Minimum | Comfortable |
|---|---|---|
| CPU | 2 cores | 6 or more, with AVX2 |
| RAM | 6 GB free | 8 GB |
| Disk | 4 GB (model + image) | 7 GB |

A GPU is not needed. More threads help, but leave some cores to the rest of the machine.

## Updates

```sh
cd Dragoman && git pull && docker compose pull && docker compose up -d
```

Read the [CHANGELOG](../../CHANGELOG.md) first: anything marked as breaking says what to change.
