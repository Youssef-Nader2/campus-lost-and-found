"""Values that must agree across deployment files; no Docker or AWS calls."""

import ipaddress
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "deploy"))
import start_aws_compose  # noqa: E402


def test_imds_firewall_allows_exactly_the_app_container_address():
    # The firewall lets only this address reach instance-role credentials. If the
    # Compose address drifts, the app loses S3 access and every upload fails.
    compose = (ROOT / "compose.aws.yaml").read_text(encoding="utf-8")
    app_ip = re.search(r"ipv4_address:\s*([0-9.]+)", compose).group(1)
    subnet = re.search(r"subnet:\s*([0-9./]+)", compose).group(1)

    assert start_aws_compose.APP_EGRESS_IP == f"{app_ip}/32"
    assert ipaddress.ip_address(app_ip) in ipaddress.ip_network(subnet)
