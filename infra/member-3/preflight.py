"""Read-only IAM and storage preflight for the existing Campus Lost & Found resources."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import re
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
PROFILE = "campus-lab"
REGION = "us-east-1"
PROJECT = "CampusLostAndFound"
MEMBER2 = "Member2"
PHASE2 = "02"
PHASE3 = "03"
EVIDENCE = ROOT / "evidence" / "member-3" / "phase-01" / "preflight.json"
JOURNAL = Path.home() / ".ssh" / "campus-lab" / "phase03-journal.json"

M2_INFRA = ROOT / "infra" / "member-2"
if str(M2_INFRA) not in sys.path:
    sys.path.insert(0, str(M2_INFRA))

from compute_aws import AWS, AWSFailure  # noqa: E402
from compute_runtime import Journal, network_ids  # noqa: E402
from compute_security import key_acl_restrictive  # noqa: E402


_SAFE_CODE = re.compile(r"\A[A-Za-z0-9._-]{1,80}\Z")
_NOT_FOUND = {"NoSuchEntity", "NoSuchBucket", "ResourceNotFoundException"}


def safe_code(value: object) -> str:
    """Keep only an AWS error code; discard stderr and response details."""
    code = getattr(value, "code", value)
    return code if isinstance(code, str) and _SAFE_CODE.fullmatch(code) else "UnclassifiedError"


def tags_by_key(tags: object) -> dict[str, str]:
    if not isinstance(tags, list):
        return {}
    return {
        item["Key"]: item["Value"]
        for item in tags
        if isinstance(item, dict)
        and isinstance(item.get("Key"), str)
        and isinstance(item.get("Value"), str)
    }


def select_owned_instance(
    rows: object, *, instance_id: str, run_id: str
) -> dict[str, Any] | None:
    """Select exactly the private-journal instance with matching ownership tags."""
    if not isinstance(rows, list):
        return None
    matches = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        tags = tags_by_key(row.get("Tags"))
        if (
            row.get("InstanceId") == instance_id
            and tags.get("Project") == PROJECT
            and tags.get("ManagedBy") == MEMBER2
            and tags.get("Phase") == PHASE3
            and tags.get("RunId") == run_id
        ):
            matches.append(row)
    return matches[0] if len(matches) == 1 else None


def instance_summary(row: dict[str, Any], network: dict[str, str]) -> dict[str, Any]:
    profile_arn = row.get("IamInstanceProfile", {}).get("Arn")
    mappings = row.get("BlockDeviceMappings") or []
    root = next(
        (
            item
            for item in mappings
            if item.get("DeviceName") == row.get("RootDeviceName")
        ),
        None,
    )
    return {
        "state": (row.get("State") or {}).get("Name", "unknown"),
        "type": row.get("InstanceType", "unknown"),
        "az": (row.get("Placement") or {}).get("AvailabilityZone", "unknown"),
        "matches_project_vpc": row.get("VpcId") == network.get("vpc"),
        "matches_public_subnet": row.get("SubnetId") == network.get("public"),
        "root_mapping_count": sum(
            item.get("DeviceName") == row.get("RootDeviceName")
            for item in mappings
        ),
        "attached_volume_count": len(mappings),
        "instance_profile_attached": bool(profile_arn),
        "instance_profile_name": (
            profile_arn.rsplit("/", 1)[-1] if isinstance(profile_arn, str) else None
        ),
        "security_group_count": len(row.get("SecurityGroups") or []),
        "root_delete_on_termination": (
            (root or {}).get("Ebs", {}).get("DeleteOnTermination")
        ),
    }


def volume_summary(rows: object) -> list[dict[str, Any]]:
    if not isinstance(rows, list):
        return []
    result = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        result.append(
            {
                "state": row.get("State", "unknown"),
                "size_gib": row.get("Size"),
                "type": row.get("VolumeType", "unknown"),
                "encrypted": row.get("Encrypted"),
                "az": row.get("AvailabilityZone", "unknown"),
                "attachment_state": [
                    item.get("State", "unknown")
                    for item in row.get("Attachments", [])
                    if isinstance(item, dict)
                ],
            }
        )
    return result


def ingress_summary(rows: object) -> dict[str, Any]:
    """Summarize ingress safely without persisting CIDRs or group identifiers."""
    permissions = [row for row in rows or [] if isinstance(row, dict)]
    projected = []
    for row in permissions:
        ipv4 = [item for item in row.get("IpRanges", []) if isinstance(item, dict)]
        prefix_lengths = []
        for item in ipv4:
            cidr = item.get("CidrIp")
            if isinstance(cidr, str) and re.fullmatch(r".+/(?:[0-9]|[12][0-9]|3[0-2])", cidr):
                prefix_lengths.append(int(cidr.rsplit("/", 1)[1]))
        projected.append(
            {
                "protocol": row.get("IpProtocol", "unknown"),
                "from_port": row.get("FromPort"),
                "to_port": row.get("ToPort"),
                "ipv4_cidr_count": len(ipv4),
                "ipv4_prefix_lengths": sorted(prefix_lengths),
                "ipv6_cidr_count": len(row.get("Ipv6Ranges", [])),
                "prefix_list_count": len(row.get("PrefixListIds", [])),
                "group_reference_count": len(row.get("UserIdGroupPairs", [])),
            }
        )
    ssh_only = (
        len(projected) == 1
        and projected[0]["protocol"] == "tcp"
        and projected[0]["from_port"] == 22
        and projected[0]["to_port"] == 22
        and projected[0]["ipv4_cidr_count"] == 1
        and projected[0]["ipv4_prefix_lengths"] == [32]
        and projected[0]["ipv6_cidr_count"] == 0
        and projected[0]["prefix_list_count"] == 0
        and projected[0]["group_reference_count"] == 0
    )
    return {"rules": projected, "ssh_only_single_ipv4_32": ssh_only}


def bucket_name_from_arn(arn: object) -> str | None:
    if not isinstance(arn, str) or not arn.startswith("arn:aws:s3:::"):
        return None
    name = arn.rsplit(":::", 1)[-1]
    return name if name and "/" not in name else None


def readonly_command(args: object) -> bool:
    """Guard the AWS CLI subcommand allowlist used by this preflight."""
    if not isinstance(args, (list, tuple)) or len(args) < 2:
        return False
    service, operation = args[0], args[1]
    allowed = {
        "sts": {"get-caller-identity"},
        "ec2": {"describe-instances", "describe-vpcs", "describe-vpc-attribute", "describe-subnets", "describe-volumes", "describe-security-groups", "describe-snapshots"},
        "iam": {"get-role", "get-instance-profile", "list-attached-role-policies", "list-role-policies", "simulate-principal-policy"},
        "s3api": {"get-bucket-versioning", "get-public-access-block", "get-bucket-encryption", "get-bucket-ownership-controls"},
        "resourcegroupstaggingapi": {"get-resources"},
    }
    return operation in allowed.get(service, set())


class Preflight:
    def __init__(self, aws: Any):
        self.aws = aws
        self.report: dict[str, Any] = {
            "schema_version": 1,
            "collected_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "profile": PROFILE,
            "region": REGION,
            "outcome": "BLOCKED",
            "identity": {"status": "NOT_CHECKED"},
            "local_ownership": {},
            "resources": {},
            "api_calls": [],
            "limitations": [
                "IAM simulation uses resource '*' and is not live authorization, prefix isolation, bucket-policy, or resource-policy evidence.",
                "Only project-tagged resources are inventoried; untagged resources are outside this ownership query.",
                "No AWS resource mutation was performed by this preflight.",
            ],
        }

    def call(self, operation: str, args: list[str], timeout: int = 15) -> Any:
        if not readonly_command(args):
            raise ValueError("Non-read-only AWS operation blocked")
        try:
            value = self.aws.call(args, timeout=timeout)
        except AWSFailure as exc:
            code = safe_code(exc)
            self.report["api_calls"].append(
                {"operation": operation, "status": "BLOCKED", "error": code}
            )
            raise
        self.report["api_calls"].append(
            {"operation": operation, "status": "PASS", "error": None}
        )
        return value

    def local_inputs(self) -> tuple[dict[str, str] | None, Any | None]:
        local: dict[str, Any] = {
            "phase02_manifest_consistency": "BLOCKED",
            "phase03_private_journal": "BLOCKED",
            "journal_state": "unavailable",
        }
        network = None
        journal = None
        try:
            network = network_ids()
            local["phase02_manifest_consistency"] = "PASS"
        except Exception as exc:  # error details may contain local IDs/paths
            local["phase02_manifest_consistency"] = "FAIL"
            local["phase02_manifest_error"] = type(exc).__name__
        try:
            if not JOURNAL.is_file() or not key_acl_restrictive(JOURNAL):
                raise OSError("private journal unavailable")
            journal = Journal.load(JOURNAL)
            local["phase03_private_journal"] = "PASS"
            local["journal_state"] = str(journal.data.get("state", "unknown"))
            local["journal_has_instance"] = bool(journal.data.get("instance_id"))
            local["journal_has_root_volume"] = bool(journal.data.get("root_volume_id"))
        except Exception as exc:  # suppress IDs, paths, and contents
            local["phase03_private_journal"] = "FAIL"
            local["phase03_journal_error"] = type(exc).__name__
        self.report["local_ownership"] = local
        return network, journal

    def run(self) -> dict[str, Any]:
        try:
            self.aws.require_history_disabled()
            self.aws.identity()
        except AWSFailure as exc:
            code = safe_code(exc)
            self.report["identity"] = {"status": "BLOCKED", "error": code}
            operation = "aws_cli_preflight" if code == "HistoryConfigurationUnsafe" else "sts.get-caller-identity"
            if not self.report["api_calls"]:
                self.report["api_calls"].append(
                    {"operation": operation, "status": "BLOCKED", "error": code}
                )
            self.report["outcome"] = "BLOCKED"
            return self.report
        self.report["identity"] = {"status": "PASS", "role": "voclabs"}
        self.report["api_calls"].append(
            {"operation": "sts.get-caller-identity", "status": "PASS", "error": None}
        )

        network, journal = self.local_inputs()
        if network:
            self.inspect_network(network)
        else:
            self.report["resources"]["network"] = {
                "status": "BLOCKED",
                "reason": "private project manifest unavailable",
            }
        self.inspect_iam()
        self.inspect_project_volumes()
        self.inspect_snapshots()
        self.inspect_tagged_s3()
        if network and journal and journal.data.get("instance_id"):
            self.inspect_compute(network, journal)
        else:
            self.report["resources"]["compute"] = {
                "status": "BLOCKED",
                "reason": "private ownership manifest or journal unavailable",
            }

        blocked = any(
            item.get("status") == "BLOCKED"
            for item in self.report["api_calls"]
        ) or any(
            value.get("status") == "BLOCKED"
            for value in self.report["resources"].values()
            if isinstance(value, dict)
        )
        self.report["outcome"] = "PARTIAL" if blocked else "PASS"
        return self.report

    def inspect_iam(self) -> None:
        iam: dict[str, Any] = {"policy_simulation": "NOT_RUN"}
        role_arn = None
        for field, args, op in (
            ("lab_role", ["iam", "get-role", "--role-name", "LabRole", "--query", "Role.{Name:RoleName,Arn:Arn}"], "iam.get-role"),
            ("instance_profile", ["iam", "get-instance-profile", "--instance-profile-name", "LabInstanceProfile", "--query", "InstanceProfile.{Name:InstanceProfileName,Roles:Roles[].RoleName}"], "iam.get-instance-profile"),
        ):
            try:
                value = self.call(op, args)
                if field == "lab_role":
                    available = isinstance(value, dict) and value.get("Name") == "LabRole"
                    role_arn = value.get("Arn") if available else None
                    iam[field] = {"status": "PASS", "available": available}
                    if available:
                        iam[field]["policy_inventory_status"] = "PASS"
                        for key, operation, policy_args in (
                            (
                                "managed_policy_count",
                                "iam.list-attached-role-policies",
                                ["iam", "list-attached-role-policies", "--role-name", "LabRole", "--query", "AttachedPolicies[].PolicyName"],
                            ),
                            (
                                "inline_policy_count",
                                "iam.list-role-policies",
                                ["iam", "list-role-policies", "--role-name", "LabRole", "--query", "PolicyNames"],
                            ),
                        ):
                            try:
                                policies = self.call(operation, policy_args)
                                iam[field][key] = len(policies or [])
                            except AWSFailure as exc:
                                iam[field]["policy_inventory_status"] = "PARTIAL"
                                iam[field][key + "_error"] = safe_code(exc)
                else:
                    roles = value.get("Roles") or [] if isinstance(value, dict) else []
                    iam[field] = {
                        "status": "PASS",
                        "available": isinstance(value, dict) and value.get("Name") == "LabInstanceProfile",
                        "role_names": roles,
                    }
            except AWSFailure as exc:
                code = safe_code(exc)
                iam[field] = {
                    "status": "NOT_FOUND" if code in _NOT_FOUND else "BLOCKED",
                    "available": False,
                    **({"error": code} if code not in _NOT_FOUND else {}),
                }
        if isinstance(role_arn, str):
            actions = [
                "s3:ListBucket",
                "s3:GetObject",
                "s3:PutObject",
                "s3:DeleteObject",
            ]
            try:
                values = self.call(
                    "iam.simulate-principal-policy",
                    [
                        "iam", "simulate-principal-policy",
                        "--policy-source-arn", role_arn,
                        "--action-names", *actions,
                        "--resource-arns", "*",
                        "--query", "EvaluationResults[].{Action:EvalActionName,Decision:EvalDecision}",
                    ],
                    timeout=20,
                )
                iam["policy_simulation"] = {
                    "status": "PASS",
                    "is_live_authorization": False,
                    "resource_scope": "* (unscoped; does not prove prefix or bucket access)",
                    "decisions": values or [],
                }
            except AWSFailure as exc:
                iam["policy_simulation"] = {
                    "status": "BLOCKED",
                    "is_live_authorization": False,
                    "error": safe_code(exc),
                }
        else:
            iam["policy_simulation"] = {
                "status": "NOT_RUN",
                "reason": "LabRole ARN unavailable",
                "is_live_authorization": False,
            }
        self.report["resources"]["iam"] = iam

    def inspect_network(self, network: dict[str, str]) -> None:
        try:
            vpcs = self.call(
                "ec2.describe-vpcs",
                ["ec2", "describe-vpcs", "--vpc-ids", network["vpc"], "--query", "Vpcs[]"],
            )
            subnets = self.call(
                "ec2.describe-subnets",
                ["ec2", "describe-subnets", "--subnet-ids", network["public"], network["private"], "--query", "Subnets[]"],
            )
            dns_support = self.call(
                "ec2.describe-vpc-attribute.dns-support",
                ["ec2", "describe-vpc-attribute", "--vpc-id", network["vpc"], "--attribute", "enableDnsSupport", "--query", "EnableDnsSupport.Value"],
            )
            dns_hostnames = self.call(
                "ec2.describe-vpc-attribute.dns-hostnames",
                ["ec2", "describe-vpc-attribute", "--vpc-id", network["vpc"], "--attribute", "enableDnsHostnames", "--query", "EnableDnsHostnames.Value"],
            )
            vpc = vpcs[0] if isinstance(vpcs, list) and len(vpcs) == 1 else {}
            by_id = {
                row.get("SubnetId"): row
                for row in subnets or []
                if isinstance(row, dict)
            }
            local_manifest = json.loads(
                (ROOT.parent / "member2-phase02-local" / "manifest.json").read_text(encoding="utf-8")
            )
            run_id = local_manifest.get("run_id")
            def tags_match(resource: dict[str, Any], name: str) -> bool:
                tags = tags_by_key(resource.get("Tags"))
                return all(
                    tags.get(key) == value
                    for key, value in {
                        "Name": name,
                        "Project": PROJECT,
                        "ManagedBy": MEMBER2,
                        "Phase": PHASE2,
                        "RunId": run_id,
                    }.items()
                )
            public = by_id.get(network["public"], {})
            private = by_id.get(network["private"], {})
            self.report["resources"]["network"] = {
                "status": "PASS",
                "vpc_available": (
                    vpc.get("VpcId") == network["vpc"]
                    and vpc.get("State") == "available"
                    and vpc.get("CidrBlock") == "10.0.0.0/16"
                    and tags_match(vpc, "campus-lf-vpc")
                ),
                "vpc_cidr": vpc.get("CidrBlock"),
                "dns_support": dns_support,
                "dns_hostnames": dns_hostnames,
                "public_subnet": {
                    "available": public.get("State") == "available",
                    "matches_project_vpc": public.get("VpcId") == network["vpc"],
                    "cidr": public.get("CidrBlock"),
                    "az": public.get("AvailabilityZone"),
                    "auto_public_ipv4": public.get("MapPublicIpOnLaunch"),
                    "tags_match": tags_match(public, "campus-lf-public"),
                },
                "private_subnet": {
                    "available": private.get("State") == "available",
                    "matches_project_vpc": private.get("VpcId") == network["vpc"],
                    "cidr": private.get("CidrBlock"),
                    "az": private.get("AvailabilityZone"),
                    "auto_public_ipv4": private.get("MapPublicIpOnLaunch"),
                    "tags_match": tags_match(private, "campus-lf-private"),
                },
            }
            topology = self.report["resources"]["network"]
            topology["expected_topology_match"] = bool(
                topology["vpc_available"]
                and topology["dns_support"] is True
                and topology["dns_hostnames"] is True
                and topology["public_subnet"]["available"]
                and topology["public_subnet"]["matches_project_vpc"]
                and topology["public_subnet"]["tags_match"]
                and topology["private_subnet"]["available"]
                and topology["private_subnet"]["matches_project_vpc"]
                and topology["private_subnet"]["tags_match"]
            )
        except AWSFailure as exc:
            self.report["resources"]["network"] = {
                "status": "BLOCKED", "error": safe_code(exc)
            }
        except Exception as exc:
            self.report["resources"]["network"] = {
                "status": "BLOCKED", "error": type(exc).__name__
            }

    def inspect_snapshots(self) -> None:
        args = [
            "ec2", "describe-snapshots", "--owner-ids", "self", "--filters",
            f"Name=tag:Project,Values={PROJECT}",
            "--query", "Snapshots[].{State:State,Encrypted:Encrypted,VolumeSize:VolumeSize,StartTime:StartTime,Tags:Tags}",
        ]
        try:
            rows = self.call("ec2.describe-snapshots", args)
            self.report["resources"]["snapshots"] = {
                "status": "PASS",
                "project_snapshot_count": len(rows or []),
                "states": [row.get("State", "unknown") for row in rows or []],
                "encrypted_count": sum(row.get("Encrypted") is True for row in rows or []),
            }
        except AWSFailure as exc:
            self.report["resources"]["snapshots"] = {
                "status": "BLOCKED", "error": safe_code(exc)
            }

    def inspect_project_volumes(self) -> None:
        args = [
            "ec2", "describe-volumes", "--filters",
            f"Name=tag:Project,Values={PROJECT}",
            "--query", "Volumes[].{State:State,Size:Size,VolumeType:VolumeType,Encrypted:Encrypted,AvailabilityZone:AvailabilityZone,Attachments:Attachments[].{State:State}}",
        ]
        try:
            rows = self.call("ec2.describe-volumes-project", args)
            summaries = volume_summary(rows)
            self.report["resources"]["ebs_inventory"] = {
                "status": "PASS",
                "project_volume_count": len(summaries),
                "volumes": summaries,
            }
        except AWSFailure as exc:
            self.report["resources"]["ebs_inventory"] = {
                "status": "BLOCKED", "error": safe_code(exc)
            }

    def inspect_tagged_s3(self) -> None:
        args = [
            "resourcegroupstaggingapi", "get-resources",
            "--resource-type-filters", "s3:bucket",
            "--tag-filters", f"Key=Project,Values={PROJECT}",
            "--query", "ResourceTagMappingList[].ResourceARN",
        ]
        try:
            arns = self.call("resourcegroupstaggingapi.get-resources", args)
            names = [bucket_name_from_arn(arn) for arn in (arns or [])]
            names = [name for name in names if name]
            buckets = []
            for name in names:
                buckets.append(self.bucket_metadata(name))
            self.report["resources"]["s3"] = {
                "status": "PASS",
                "project_bucket_count": len(names),
                "bucket_metadata": buckets,
                "object_listing_performed": False,
            }
        except AWSFailure as exc:
            self.report["resources"]["s3"] = {
                "status": "BLOCKED",
                "project_bucket_count": None,
                "error": safe_code(exc),
                "object_listing_performed": False,
            }

    def bucket_metadata(self, name: str) -> dict[str, Any]:
        result: dict[str, Any] = {"versioning": "UNAVAILABLE", "public_access_block": "UNAVAILABLE", "encryption": "UNAVAILABLE", "ownership_controls": "UNAVAILABLE"}
        commands = (
            ("versioning", ["s3api", "get-bucket-versioning", "--bucket", name, "--query", "Status"]),
            ("public_access_block", ["s3api", "get-public-access-block", "--bucket", name, "--query", "PublicAccessBlockConfiguration"]),
            ("encryption", ["s3api", "get-bucket-encryption", "--bucket", name, "--query", "ServerSideEncryptionConfiguration.Rules[].ApplyServerSideEncryptionByDefault.SSEAlgorithm"]),
            ("ownership_controls", ["s3api", "get-bucket-ownership-controls", "--bucket", name, "--query", "OwnershipControls.Rules[].ObjectOwnership"]),
        )
        for key, args in commands:
            try:
                value = self.call(f"s3api.{args[1]}", args)
                if key == "public_access_block" and isinstance(value, dict):
                    result[key] = all(value.get(flag) is True for flag in ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets"))
                elif key == "encryption":
                    result[key] = sorted(set(value or []))
                elif key == "ownership_controls":
                    result[key] = sorted(set(value or []))
                else:
                    result[key] = value or "NOT_ENABLED"
            except AWSFailure as exc:
                code = safe_code(exc)
                result[key] = "NOT_CONFIGURED" if code in {"NoSuchPublicAccessBlockConfiguration", "ServerSideEncryptionConfigurationNotFoundError", "OwnershipControlsNotFoundError"} else code
        return result

    def inspect_compute(self, network: dict[str, str], journal: Any) -> None:
        instance_id = journal.data.get("instance_id")
        run_id = journal.data.get("run_id")
        if not isinstance(instance_id, str) or not isinstance(run_id, str):
            self.report["resources"]["compute"] = {"status": "BLOCKED", "reason": "private journal fields unavailable"}
            return
        args = [
            "ec2", "describe-instances", "--filters",
            f"Name=tag:Project,Values={PROJECT}",
            f"Name=tag:ManagedBy,Values={MEMBER2}",
            f"Name=tag:Phase,Values={PHASE3}",
            f"Name=tag:RunId,Values={run_id}",
            "--query", "Reservations[].Instances[]",
        ]
        try:
            rows = self.call("ec2.describe-instances", args, timeout=20)
        except AWSFailure as exc:
            self.report["resources"]["compute"] = {"status": "BLOCKED", "error": safe_code(exc)}
            return
        row = select_owned_instance(rows, instance_id=instance_id, run_id=run_id)
        if row is None:
            self.report["resources"]["compute"] = {"status": "BLOCKED", "reason": "unique private-journal/tag match unavailable"}
            return

        summary = instance_summary(row, network)
        summary["status"] = "PASS"
        summary["matches_journal_root_volume"] = None
        summary["inbound_ports"] = []
        volume_ids = [
            item.get("Ebs", {}).get("VolumeId")
            for item in row.get("BlockDeviceMappings", [])
            if item.get("Ebs", {}).get("VolumeId")
        ]
        if volume_ids:
            try:
                volumes = self.call(
                    "ec2.describe-volumes-attached-to-instance",
                    ["ec2", "describe-volumes", "--volume-ids", *volume_ids, "--query", "Volumes[]"],
                )
                summary["attached_volumes"] = volume_summary(volumes)
                root_ids = [
                    item.get("Ebs", {}).get("VolumeId")
                    for item in row.get("BlockDeviceMappings", [])
                    if item.get("DeviceName") == row.get("RootDeviceName")
                ]
                summary["matches_journal_root_volume"] = (
                    len(root_ids) == 1
                    and root_ids[0] == journal.data.get("root_volume_id")
                )
            except AWSFailure as exc:
                summary["volume_read_error"] = safe_code(exc)
        group_ids = [
            item.get("GroupId")
            for item in row.get("SecurityGroups", [])
            if item.get("GroupId")
        ]
        if group_ids:
            try:
                groups = self.call(
                    "ec2.describe-security-groups",
                    ["ec2", "describe-security-groups", "--group-ids", *group_ids, "--query", "SecurityGroups[].IpPermissions[]"],
                )
                summary["inbound"] = ingress_summary(groups)
                ports = set()
                for item in summary["inbound"]["rules"]:
                    if item["protocol"] == "-1":
                        ports.add("ALL")
                    elif item["from_port"] is not None:
                        end = item["to_port"] if item["to_port"] is not None else item["from_port"]
                        ports.add(item["from_port"] if end == item["from_port"] else f"{item['from_port']}-{end}")
                summary["inbound_ports"] = sorted(ports, key=str)
            except AWSFailure as exc:
                summary["security_group_read_error"] = safe_code(exc)
        self.report["resources"]["compute"] = summary


def write_report(report: dict[str, Any]) -> None:
    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    audit = Preflight(AWS())
    try:
        report = audit.run()
    except Exception as exc:
        # Never print local paths, IDs, or raw subprocess/API errors.
        report = audit.report
        report["outcome"] = "BLOCKED"
        report["fatal_error"] = type(exc).__name__
    write_report(report)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["outcome"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
