# Put it on a server

By default Dragoman only listens on `127.0.0.1`: only programs on the same machine can reach it. That is the safest setup when your app runs next to it.

## Your app runs in Docker on the same machine

Put both on a Docker network that belongs to neither stack, and give the API a fixed name. Do not join `dragoman_default`: its name depends on the Dragoman folder, and it disappears with `docker compose down`, after which your app's `docker compose up` fails.

1. Create the network once:

   ```sh
   docker network create dragoman
   ```

2. In the Dragoman folder, add a `compose.override.yaml` (ignored by git, read by `docker compose` automatically):

   ```yaml
   services:
     api:
       container_name: dragoman-api   # stable host name; the default is "<folder>-api-1"
       networks: [default, dragoman]
   networks:
     dragoman:
       external: true
   ```

3. In your app's compose file:

   ```yaml
   services:
     app:
       networks: [default, dragoman]
       environment:
         DRAGOMAN_URL: http://dragoman-api:8090
   networks:
     dragoman:
       external: true
   ```

Run `docker compose up -d` in both folders. Either stack can now be removed and started again in any order. The API port does not need to be published for this; keep `BIND=127.0.0.1`, or add `ports: !reset []` under `api` in the override to remove it. If you start Dragoman with `-f` files (the GPU overrides), add `-f compose.override.yaml` too: it is only read automatically without `-f`.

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
