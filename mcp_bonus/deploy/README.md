# Separate HTTPS demo for EC2

> **Public deployment for the bonus (Claude, Codex, agent):** use the `public` profile, with Caddy on 443, a Let's Encrypt certificate and the in-app agent. Its steps are in [../README.md#deploy-public-https-on-port-443](../README.md#deploy-public-https-on-port-443). This page describes the `local` profile (Nginx with a generated demo CA). `prepare.py` without `--public` selects it automatically through `COMPOSE_PROFILES=local`.

This Compose project runs Nginx, the MCP adapter, a private FastAPI instance, and PostgreSQL on one host. Only Nginx is published. The FastAPI instance uses its own PostgreSQL volume and report ownership table. The existing project can continue using its own containers and storage. Use synthetic data throughout this demo.

## Local rehearsal

Use Docker with Linux containers, Docker Compose, and Python 3.12. Run these commands from the repository root. Activate the isolated MCP virtual environment from the [local MCP setup](../README.md#install-and-start-the-disposable-database), or create a new one with `python -m venv .venv/mcp-https` and activate it. Install the helper dependencies in the active environment with `python -m pip install -r mcp_bonus/requirements.txt`. Compose starts its own database and services.

```sh
python -m mcp_bonus.deploy.prepare .local-data/mcp-ec2-demo
docker compose --env-file .local-data/mcp-ec2-demo/.env -f mcp_bonus/deploy/compose.yaml config --quiet
docker compose --env-file .local-data/mcp-ec2-demo/.env -f mcp_bonus/deploy/compose.yaml up --build --wait
python -m mcp_bonus.deploy.verify .local-data/mcp-ec2-demo
```

The default endpoint is `https://127.0.0.1:18443/mcp`. The verification client trusts the generated `ca.crt`, checks certificate and host verification, and uses two synthetic user tokens. It tests creation, search, retrieval, cross-user isolation, rejected credentials, rejected Host and Origin headers, and the public boundary for `/reports`. It prints the created report ID. To check persistence, restart the demo database and API, wait for the project to be healthy, and rerun `verify` with `--report-id` followed by that ID.

## Prepare an authorized Learner Lab session

The course requires instructor approval for deployment and network changes (pp. 3–4 and 8). Assume an approved EC2 Linux instance with Docker Compose, sufficient memory and disk space, and an available `443` listener. The default bridge subnets and trusted peer addresses are listed in [`.env.example`](.env.example). Adjust each subnet and its corresponding peer together if an existing network overlaps.

Use the instance's approved reachable IPv4 address as the certificate identity. Use its approved private interface IPv4 address for the host bind. EC2 maps the public address to the private interface. The certificate helper accepts an IP address directly, so the demo needs no domain. The certificate is signed by a new seven-day demo CA, whose signing key exists only during generation. Transfer `ca.crt` to the approved client by a trusted channel and configure it as a CA for that client. For a Node-based MCP client, set `NODE_EXTRA_CA_CERTS` before launch. Verify the certificate and address on each connection. Keep the server key and full token file on the host, and give each approved client only its assigned token through a secure channel. [EC2 addressing](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-instance-addressing.html) · [MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)

From the separate demo checkout on the authorized host, use the locally verified code and images. Set `PUBLIC_IPV4` and `PRIVATE_IPV4` from the approved instance details before running the commands. Use a Python 3.12 virtual environment for the certificate helper.

```sh
python3.12 -m venv .venv/mcp-https
. .venv/mcp-https/bin/activate
python -m pip install -r mcp_bonus/requirements.txt
python -m mcp_bonus.deploy.prepare .local-data/mcp-ec2-demo \
  --host "$PUBLIC_IPV4" --bind "$PRIVATE_IPV4" --port 443
docker compose --env-file .local-data/mcp-ec2-demo/.env -f mcp_bonus/deploy/compose.yaml config --quiet
docker compose --env-file .local-data/mcp-ec2-demo/.env -f mcp_bonus/deploy/compose.yaml up --build --wait
```

Before admitting traffic, confirm that the security group permits `443/tcp` only from the approved demo clients and that container access to instance metadata is blocked for this project. Check that Nginx is the only published demo listener and that the existing application and its database remain healthy. Use the printed HTTPS origin plus `/mcp`, with the CA and an individual bearer token, for the remote smoke check. Keep the recorded observations sanitized. Learner Lab public IPv4 addresses may change after stop/start. A new address requires matching certificate material and origin configuration. For a new disposable session, generate a fresh runtime directory and select a distinct project name consistently. [Course requirements](../../docs/requirements.md) · [EC2 security groups](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-rules-reference.html)

## Runtime files and cleanup

Keep the generated runtime directory private to the operator. The `.env` file contains only configuration. Compose mounts individual secret files into the services that consume them. The MCP adapter gets the per-user tokens and its internal API token. The PostgreSQL runtime password is mounted only into the private API and the database bootstrap. Nginx uses the TLS files from [the HTTPS configuration](https.conf) and forwards `/mcp` without response buffering. [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) · [Nginx proxy configuration](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering)

Revoke the temporary `443` ingress rule recorded for this demo. Then stop the demo project with the same env file, Compose file, and project name used at startup.

```sh
docker compose --env-file .local-data/mcp-ec2-demo/.env -f mcp_bonus/deploy/compose.yaml down
```

`down` retains the demo's named PostgreSQL volume. For an authorized disposal of the synthetic dataset, check that the selected volume has the matching demo Compose project label, then use `down --volumes` with the same demo project arguments. Remove the private runtime files only when that demo is retired. Retain the existing project's volumes, access rules, and service configuration.
