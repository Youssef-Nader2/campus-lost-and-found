"""Read-only checks for the installed guest demos. Print fixed, safe summaries."""

import hashlib
import http.client
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


class CheckFailed(Exception):
    pass


def require(condition, message):
    if not condition:
        raise CheckFailed(message)


def metadata_instance():
    connection = http.client.HTTPConnection("169.254.169.254", timeout=3)
    try:
        connection.request(
            "PUT",
            "/latest/api/token",
            headers={"X-aws-ec2-metadata-token-ttl-seconds": "30"},
        )
        reply = connection.getresponse()
        require(reply.status == 200, "IMDSv2 token request failed")
        token = reply.read(1024).decode("ascii")
        connection.request(
            "GET",
            "/latest/meta-data/instance-id",
            headers={"X-aws-ec2-metadata-token": token},
        )
        reply = connection.getresponse()
        require(reply.status == 200, "EC2 identity read failed")
        return reply.read(128).decode("ascii")
    finally:
        connection.close()


def photo(config):
    connection = http.client.HTTPConnection("127.0.0.1", 8080, timeout=5)
    try:
        connection.request("GET", "/reports/" + config["fixture"] + "/photo")
        reply = connection.getresponse()
        require(reply.status == 307, "app photo route did not return 307")
        target = urlsplit(reply.getheader("Location") or "")
    finally:
        connection.close()

    bucket = config["bucket"]
    host = target.hostname or ""
    virtual = host in {
        f"{bucket}.s3.amazonaws.com",
        f"{bucket}.s3.us-east-1.amazonaws.com",
    }
    regional = host in {"s3.amazonaws.com", "s3.us-east-1.amazonaws.com"}
    path = unquote(target.path)
    if regional and path.startswith(f"/{bucket}/"):
        path = path[len(bucket) + 1 :]
    else:
        regional = False
    require(
        target.scheme == "https"
        and (virtual or regional)
        and not target.username
        and target.port is None,
        "app did not sign the approved AWS bucket endpoint",
    )
    require(
        re.fullmatch(r"/reports/[0-9a-f]{32}/photo", path),
        "signed object does not match the photo key layout",
    )

    parameters = parse_qs(target.query)
    require(
        parameters.get("X-Amz-Algorithm") == ["AWS4-HMAC-SHA256"]
        and parameters.get("X-Amz-Expires") == ["900"]
        and parameters.get("X-Amz-Security-Token")
        and parameters.get("X-Amz-Signature"),
        "expected the app's short-lived SigV4 authorization",
    )
    issued = datetime.strptime(parameters["X-Amz-Date"][0], "%Y%m%dT%H%M%SZ").replace(
        tzinfo=timezone.utc
    )
    age = (datetime.now(timezone.utc) - issued).total_seconds()
    require(-30 <= age < 300, "app photo URL is outside the freshness window")

    opener = build_opener(NoRedirect)
    with opener.open(Request(target.geturl()), timeout=8) as response:
        require(response.status == 200, "signed photo GET did not return 200")
        require(
            response.headers.get_content_type() == "image/png", "unexpected photo type"
        )
        require(
            response.headers.get("x-amz-server-side-encryption") == "AES256",
            "unexpected photo encryption",
        )
        data = response.read(5 * 1024 * 1024 + 1)
    require(0 < len(data) <= 5 * 1024 * 1024, "invalid photo size")
    digest = hashlib.sha256(data).hexdigest()
    require(
        digest == config["photo_sha256"], "retained synthetic photo checksum differs"
    )
    try:
        with opener.open(
            Request(target._replace(query="", fragment="").geturl()), timeout=8
        ):
            raise CheckFailed("unsigned photo GET unexpectedly succeeded")
    except HTTPError as exc:
        require(exc.code == 403, "unsigned photo GET did not return 403")
        exc.close()
    print(
        f"Photo: app redirect 307; SigV4 expiry 900s; signed GET 200; unsigned GET 403; PNG {len(data)} bytes; SSE-S3"
    )
    print(f"Photo SHA-256: {digest} (matches retained synthetic evidence)")


def main():
    config = json.loads(Path(sys.argv[2]).read_text())
    if sys.argv[1] == "instance":
        require(metadata_instance() == config["instance"], "unexpected EC2 instance")
    elif sys.argv[1] == "photo":
        photo(config)
    else:
        raise ValueError("unknown probe")


if __name__ == "__main__":
    try:
        main()
    except HTTPError as error:
        print(
            f"Storage verification failed: signed AWS request returned HTTP {error.code}",
            file=sys.stderr,
        )
        sys.exit(1)
    except CheckFailed as error:
        print(f"Live verification failed: {error}", file=sys.stderr)
        sys.exit(1)
    except Exception as error:
        print(
            f"Live verification failed ({type(error).__name__}); details suppressed",
            file=sys.stderr,
        )
        sys.exit(1)
