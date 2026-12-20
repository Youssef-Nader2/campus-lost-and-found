"""Create a fresh, private runtime directory for the synthetic Compose demo."""

import argparse
import json
import os
import re
import tempfile
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address
from pathlib import Path
from secrets import token_urlsafe

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


def host_identity(host: str) -> x509.IPAddress | x509.DNSName:
    try:
        return x509.IPAddress(IPv4Address(host))
    except ValueError:
        labels = host.split(".")
        if (
            len(host) > 253
            or not any(letter.isalpha() for letter in host)
            or not all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                for label in labels
            )
        ):
            raise ValueError("Use an IPv4 address or DNS hostname") from None
        return x509.DNSName(host)


def certificate(subject, issuer, key, valid_from, valid_until):
    return (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(valid_from)
        .not_valid_after(valid_until)
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(key.public_key()), False
        )
    )


def issue_tls(identity):
    now = datetime.now(UTC)
    valid_from = now - timedelta(minutes=5)
    valid_until = now + timedelta(days=7)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    leaf_key = ec.generate_private_key(ec.SECP256R1())
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Campus MCP Demo CA")])
    leaf_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Campus MCP Demo")])
    ca_cert = (
        certificate(ca_name, ca_name, ca_key, valid_from, valid_until)
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
        .add_extension(
            x509.KeyUsage(False, False, False, False, False, True, True, None, None),
            True,
        )
        .sign(ca_key, hashes.SHA256())
    )
    leaf_cert = (
        certificate(leaf_name, ca_name, leaf_key, valid_from, valid_until)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
        .add_extension(x509.SubjectAlternativeName([identity]), False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
            False,
        )
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
        .sign(ca_key, hashes.SHA256())
    )
    return {
        "ca.crt": ca_cert.public_bytes(serialization.Encoding.PEM),
        "tls.crt": leaf_cert.public_bytes(serialization.Encoding.PEM),
        "tls.key": leaf_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
    }


def rehost(runtime: Path, host: str) -> None:
    """Update the public origin while keeping the existing runtime secrets."""
    if not isinstance(host_identity(host), x509.DNSName):
        raise ValueError("Public mode requires a DNS hostname")
    env_file = runtime / ".env"
    if env_file.is_symlink():
        raise ValueError("The runtime environment file must not be a symbolic link")
    lines = env_file.read_text(encoding="utf-8").splitlines()
    settings = {}
    for line in lines:
        if line.strip() and not line.lstrip().startswith("#"):
            name, value = line.split("=", 1)
            if name in settings:
                raise ValueError("Duplicate setting in runtime environment file")
            settings[name] = value
    if (
        settings.get("COMPOSE_PROFILES") != "public"
        or settings.get("MCP_DEMO_HTTPS_PORT") != "443"
        or settings.get("MCP_TLS") != "acme"
        or settings.get("MCP_DEMO_RUNTIME_DIR") != f"'{runtime.as_posix()}'"
        or not settings.get("MCP_PUBLIC_HOST")
        or settings.get("MCP_DEMO_PUBLIC_ORIGIN")
        != f"https://{settings.get('MCP_PUBLIC_HOST')}"
    ):
        raise ValueError("Expected the existing public ACME runtime directory")
    for name in (
        "mcp_bootstrap_password",
        "mcp_migrator_password",
        "mcp_runtime_password",
        "mcp_api_token",
        "mcp_user_tokens",
    ):
        secret = runtime / name
        if not secret.is_file() or secret.is_symlink() or not secret.stat().st_size:
            raise ValueError("Existing runtime secrets are incomplete")
    replacements = {
        "MCP_PUBLIC_HOST": host,
        "MCP_DEMO_PUBLIC_ORIGIN": f"https://{host}",
    }
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=runtime, delete=False
    ) as output:
        temporary = Path(output.name)
        try:
            for line in lines:
                name = line.partition("=")[0]
                output.write(
                    f"{name}={replacements[name]}" if name in replacements else line
                )
                output.write("\n")
            output.close()
            os.replace(temporary, env_file)
        finally:
            temporary.unlink(missing_ok=True)
    print(f"MCP endpoint: https://{host}/mcp\nAgent page: https://{host}/agent/")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtime_dir", type=Path)
    parser.add_argument(
        "--rehost",
        action="store_true",
        help="Update the hostname of an existing public ACME runtime without replacing credentials",
    )
    parser.add_argument(
        "--host", default="127.0.0.1", help="IPv4 address or DNS name clients use"
    )
    parser.add_argument("--bind", type=IPv4Address, default=IPv4Address("127.0.0.1"))
    parser.add_argument("--port", type=int, default=18443)
    parser.add_argument(
        "--public",
        action="store_true",
        help="Public mode: Caddy on 443 with a Let's Encrypt certificate for --host, "
        "plus the in-app AI agent",
    )
    parser.add_argument(
        "--tls",
        choices=("acme", "internal"),
        default="acme",
        help="Public mode only: 'internal' uses Caddy's test CA for a local rehearsal",
    )
    args = parser.parse_args()
    if args.rehost:
        if (
            args.public
            or args.tls != "acme"
            or args.port != 18443
            or args.bind != IPv4Address("127.0.0.1")
        ):
            parser.error("Use --rehost with --host and the existing runtime directory")
        try:
            rehost(args.runtime_dir.resolve(), args.host.lower())
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        return
    if args.public:
        if isinstance(host_identity(args.host.lower()), x509.IPAddress):
            parser.error("--public needs a DNS name, e.g. 203-0-113-7.sslip.io")
        args.port = 443
        if args.bind == IPv4Address("127.0.0.1") and args.tls == "acme":
            args.bind = IPv4Address("0.0.0.0")
    host = args.host.lower()
    identity = host_identity(host)
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    runtime = args.runtime_dir.resolve()
    if any(char in runtime.as_posix() for char in "'\r\n"):
        parser.error("runtime directory cannot contain quotes or line breaks")
    runtime.mkdir(parents=True, mode=0o700, exist_ok=False)
    files = issue_tls(identity)
    for name in (
        "mcp_bootstrap_password",
        "mcp_migrator_password",
        "mcp_runtime_password",
        "mcp_api_token",
    ):
        files[name] = token_urlsafe(32).encode()
    # The LLM key is read from the operator's environment, never from a file in Git.
    files["llm_api_key"] = os.environ.get("LLM_API_KEY", "").strip().encode()
    files["mcp_user_tokens"] = json.dumps(
        {user: token_urlsafe(32) for user in ("alice", "bob")}
    ).encode()
    # Compose bind-mounts only the assigned files. The private parent directory
    # protects host access while unprivileged container users can read their mounts.
    for name, value in files.items():
        path = runtime / name
        path.write_bytes(value)
        path.chmod(0o444)
    origin = f"https://{host}" + (f":{args.port}" if args.port != 443 else "")
    (runtime / ".env").write_text(
        f"MCP_DEMO_RUNTIME_DIR='{runtime.as_posix()}'\n"
        f"MCP_DEMO_BIND_IP={args.bind}\n"
        f"MCP_DEMO_HTTPS_PORT={args.port}\n"
        f"MCP_DEMO_PUBLIC_ORIGIN={origin}\n"
        + (
            f"COMPOSE_PROFILES=public\nMCP_PUBLIC_HOST={host}\nMCP_TLS={args.tls}\n"
            if args.public
            else "COMPOSE_PROFILES=local\n"
        ),
        encoding="utf-8",
    )
    (runtime / ".env").chmod(0o600)
    print(f"Prepared {runtime}\nMCP endpoint: {origin}/mcp")
    if args.public:
        print(f"Agent page:   {origin}/agent/")
        if not files["llm_api_key"]:
            print("LLM_API_KEY was not set: write the key to llm_api_key before 'up'.")


if __name__ == "__main__":
    main()
