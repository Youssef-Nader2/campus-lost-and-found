"""Bounded IAM Phase 02 review and guarded LabInstanceProfile association."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import re
import sys
import time
from typing import Any
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "evidence" / "member-3" / "phase-02" / "iam-review.json"
PROFILE_NAME = "LabInstanceProfile"
ROLE_NAME = "LabRole"
EXPECTED_CLI_ROLE = "voclabs"
MAX_POLICIES = 20
SIM_BUCKET = "campus-lf-phase02-policy-simulation"
SIM_REPORT_OBJECT = f"arn:aws:s3:::{SIM_BUCKET}/reports/{'0' * 32}/photo"
SIM_OUTSIDE_OBJECT = f"arn:aws:s3:::{SIM_BUCKET}/outside-prefix/synthetic-object"
SIM_BUCKET_ARN = f"arn:aws:s3:::{SIM_BUCKET}"
SAFE_NAME = re.compile(r"\A[A-Za-z0-9+=,.@_-]{1,128}\Z")
SAFE_ERROR = re.compile(r"\A[A-Za-z0-9._-]{1,80}\Z")

M2_INFRA = ROOT / "infra" / "member-2"
if str(M2_INFRA) not in sys.path:
    sys.path.insert(0, str(M2_INFRA))

from compute_aws import AWS, AWSFailure  # noqa: E402
from compute_runtime import Journal, network_ids  # noqa: E402
from compute_security import key_acl_restrictive  # noqa: E402
from preflight import ingress_summary, select_owned_instance, tags_by_key  # noqa: E402

JOURNAL = Path.home() / ".ssh" / "campus-lab" / "phase03-journal.json"

READ_ONLY = {
    ("sts", "get-caller-identity"),
    ("iam", "get-role"),
    ("iam", "get-instance-profile"),
    ("iam", "list-attached-role-policies"),
    ("iam", "list-role-policies"),
    ("iam", "get-policy"),
    ("iam", "get-policy-version"),
    ("iam", "get-role-policy"),
    ("iam", "simulate-principal-policy"),
    ("ec2", "describe-instances"),
    ("ec2", "describe-volumes"),
    ("ec2", "describe-security-groups"),
    ("ec2", "describe-iam-instance-profile-associations"),
}
WRITE = {("ec2", "associate-iam-instance-profile")}


def safe_error(value: object) -> str:
    code = getattr(value, "code", value)
    return code if isinstance(code, str) and SAFE_ERROR.fullmatch(code) else "UnclassifiedError"


def safe_policy_name(name: object, arn: object, index: int) -> str:
    if isinstance(arn, str) and ":iam::aws:policy/" in arn and isinstance(name, str) and SAFE_NAME.fullmatch(name):
        return name
    return f"customer-managed-policy-{index}"


def flat_strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, str)]
    return []


def policy_document(value: object) -> dict[str, Any] | None:
    if isinstance(value, dict):
        return value
    if not isinstance(value, str):
        return None
    text = value
    if text.startswith(("%7B", "%7b")):
        text = unquote(text)
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def condition_summary(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {"operators": [], "keys": [], "value_count": 0, "value_types": []}
    operators = sorted(str(key) for key in value)
    keys: set[str] = set()
    count = 0
    value_types: set[str] = set()
    for operator in value.values():
        if not isinstance(operator, dict):
            continue
        for key, condition_value in operator.items():
            keys.add(str(key))
            count += len(condition_value) if isinstance(condition_value, list) else 1
            values = condition_value if isinstance(condition_value, list) else [condition_value]
            value_types.update(type(item).__name__ for item in values)
    return {"operators": operators, "keys": sorted(keys), "value_count": count, "value_types": sorted(value_types)}


def resource_scope(value: str) -> dict[str, Any]:
    if value == "*":
        return {"kind": "all-resources", "wildcard": True, "broad_wildcard": True}
    parts = value.split(":", 5)
    if len(parts) != 6 or parts[0] != "arn":
        wildcard = "*" in value or "?" in value
        return {"kind": "non-arn-resource", "wildcard": wildcard, "broad_wildcard": wildcard}
    service, region, account, resource = parts[2], parts[3], parts[4], parts[5]
    wildcard = any(char in value for char in "*?")
    if service == "s3":
        if "/" not in resource:
            kind = "s3-bucket"
            broad_wildcard = wildcard
        else:
            object_pattern = resource.split("/", 1)[1]
            if object_pattern == "reports/*":
                kind = "s3-reports-prefix"
                broad_wildcard = False
            elif object_pattern == "*":
                kind = "s3-all-objects-in-bucket"
                broad_wildcard = True
            elif object_pattern.startswith("reports/"):
                kind = "s3-reports-object-or-subprefix"
                broad_wildcard = False
            else:
                kind = "s3-other-object-prefix"
                broad_wildcard = wildcard
    elif service == "iam":
        kind = "iam-" + resource.split("/", 1)[0]
        broad_wildcard = wildcard
    elif service == "ec2":
        kind = "ec2-" + resource.split("/", 1)[0]
        broad_wildcard = wildcard
    else:
        kind = service + "-resource"
        broad_wildcard = wildcard
    return {
        "kind": kind,
        "region_scope": "all-regions" if region == "*" else "regional" if region else "global",
        "account_scope": "any-account" if account == "*" else "account-scoped" if account else "service-defined",
        "wildcard": wildcard,
        "broad_wildcard": broad_wildcard,
    }


def summarize_statement(statement: object) -> dict[str, Any]:
    if not isinstance(statement, dict):
        return {"effect": "unknown", "malformed": True}
    actions = sorted(set(flat_strings(statement.get("Action"))))
    wildcard_actions = [item for item in actions if "*" in item or "?" in item]
    not_actions = sorted(set(flat_strings(statement.get("NotAction"))))
    resources = sorted(set(flat_strings(statement.get("Resource"))))
    not_resources = sorted(set(flat_strings(statement.get("NotResource"))))
    conditions = condition_summary(statement.get("Condition"))
    principal = statement.get("Principal")
    principal_summary: dict[str, Any] | None = None
    if principal is not None:
        if principal == "*":
            principal_summary = {"wildcard": True, "types": ["*"]}
        elif isinstance(principal, dict):
            principal_summary = {
                "wildcard": any(any("*" in value for value in flat_strings(item)) for item in principal.values()),
                "types": sorted(str(item) for item in principal),
                "service_principals": sorted(set(flat_strings(principal.get("Service")))),
                "aws_principal_count": len(flat_strings(principal.get("AWS"))),
            }
        else:
            principal_summary = {"wildcard": False, "types": ["redacted"]}
    return {
        "effect": statement.get("Effect", "unknown"),
        "action_patterns": actions[:100],
        "action_pattern_count": len(actions),
        "wildcard_action_patterns": wildcard_actions[:100],
        "contains_wildcard_actions": bool(wildcard_actions),
        "uses_not_action": bool(not_actions),
        "not_action_pattern_count": len(not_actions),
        "resource_scopes": [resource_scope(item) for item in resources[:100]],
        "resource_count": len(resources),
        "resource_wildcard": any(scope.get("broad_wildcard") for scope in [resource_scope(item) for item in resources]),
        "uses_not_resource": bool(not_resources),
        "not_resource_count": len(not_resources),
        "conditions": conditions,
        **({"principal": principal_summary} if principal_summary is not None else {}),
    }


def summarize_document(value: object) -> dict[str, Any]:
    document = policy_document(value)
    if not document:
        return {"status": "UNAVAILABLE", "reason": "PolicyDocumentParseFailed"}
    statements = document.get("Statement", [])
    if isinstance(statements, dict):
        statements = [statements]
    if not isinstance(statements, list):
        return {"status": "UNAVAILABLE", "reason": "PolicyStatementsMalformed"}
    summary = [summarize_statement(item) for item in statements]
    allow = [item for item in summary if item.get("effect") == "Allow"]
    known_runtime = {"s3:GetObject", "s3:PutObject", "s3:DeleteObject"}
    broader = False
    for statement, item in zip(statements, summary):
        if item.get("effect") != "Allow":
            continue
        actions = flat_strings(statement.get("Action")) if isinstance(statement, dict) else []
        if (
            item.get("resource_wildcard")
            or item.get("uses_not_action")
            or item.get("uses_not_resource")
            or item.get("contains_wildcard_actions")
            or any(pattern not in known_runtime for pattern in actions)
            or item.get("resource_count", 0) == 0
        ):
            broader = True
            break
    return {
        "status": "PASS",
        "statement_count": len(summary),
        "allow_statement_count": sum(item.get("effect") == "Allow" for item in summary),
        "deny_statement_count": sum(item.get("effect") == "Deny" for item in summary),
        "allow_has_wildcard_actions": any(item.get("wildcard_action_patterns") for item in allow),
        "allow_has_wildcard_resources": any(item.get("resource_wildcard") for item in allow),
        "beyond_minimal_runtime_scope": broader,
        "statements": summary,
    }


def iam_role_arn_from_sts(arn: object) -> str | None:
    if not isinstance(arn, str):
        return None
    match = re.fullmatch(r"arn:(aws(?:-[a-z]+)?):sts::(\d{12}):assumed-role/([^/]+)/[^/]+", arn)
    if not match or match.group(3) != EXPECTED_CLI_ROLE:
        return None
    return f"arn:{match.group(1)}:iam::{match.group(2)}:role/{match.group(3)}"


class IAMPhase02:
    def __init__(self, aws: Any, *, sleeper=time.sleep):
        self.aws = aws
        self.sleeper = sleeper
        self.events: list[dict[str, Any]] = []
        self.result: dict[str, Any] = {
            "schema_version": 1,
            "collected_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "profile": "campus-lab",
            "region": "us-east-1",
            "outcome": "BLOCKED",
            "identity": {"status": "NOT_CHECKED"},
            "target": {},
            "profile_review": {},
            "role_review": {},
            "simulations": [],
            "association": {"status": "NOT_ATTEMPTED"},
            "api_calls": self.events,
            "limitations": [
                "Policy simulations are not live authorization tests and do not include every account, session, resource-policy, or network context.",
                "Illustrative S3 resources do not exist; simulations do not prove access to a future bucket.",
                "Policy documents, account identifiers, ARNs, resource IDs, session data, and condition values are not persisted.",
            ],
        }
        self.network: dict[str, str] | None = None
        self.journal: Any | None = None
        self.instance: dict[str, Any] | None = None
        self.initial_ingress: object = None
        self.initial_group_ids: list[str] = []
        self.role_arn: str | None = None
        self.operator_role_arn: str | None = None
        self.instance_arn: str | None = None
        self.policy_review_complete = False
        self.role_is_broad = True
        self.role_simulation_gate_pass = False

    def call(self, args: list[str], *, dry: bool = False, timeout: int = 15) -> Any:
        operation = (args[0], args[1]) if len(args) >= 2 else ("", "")
        if dry:
            if operation not in WRITE:
                raise ValueError("Unapproved AWS dry-run operation blocked")
        elif operation not in READ_ONLY:
            raise ValueError("AWS operation is not in the Phase 02 read-only allowlist")
        try:
            value = self.aws.call(args, dry=dry, timeout=timeout)
        except AWSFailure as exc:
            self.events.append({
                "operation": ".".join(operation),
                "status": "BLOCKED",
                "error": safe_error(exc),
                "dry_run": dry,
            })
            raise
        self.events.append({
            "operation": ".".join(operation),
            "status": "PASS",
            "error": None,
            "dry_run": dry,
        })
        return value

    def load_private_target(self) -> bool:
        try:
            self.network = network_ids()
            if not JOURNAL.is_file() or not key_acl_restrictive(JOURNAL):
                raise OSError("private journal unavailable")
            self.journal = Journal.load(JOURNAL)
            instance_id = self.journal.data.get("instance_id")
            run_id = self.journal.data.get("run_id")
            if not isinstance(instance_id, str) or not isinstance(run_id, str):
                raise ValueError("private ownership fields unavailable")
            self.result["target"]["local_manifest_consistency"] = "PASS"
            self.result["target"]["private_journal_acl"] = "PASS"
        except Exception as exc:
            self.result["target"].update({
                "local_manifest_consistency": "BLOCKED",
                "private_journal_acl": "BLOCKED",
                "local_error": type(exc).__name__,
            })
            return False
        try:
            rows = self.call([
                "ec2", "describe-instances", "--instance-ids", instance_id,
                "--query", "Reservations[].Instances[]",
            ])
            selected = select_owned_instance(
                rows, instance_id=instance_id, run_id=run_id
            )
            if selected is None:
                raise ValueError("unique private-journal/tag instance not found")
            if selected.get("VpcId") != self.network.get("vpc") or selected.get("SubnetId") != self.network.get("public"):
                raise ValueError("private manifest placement mismatch")
            self.instance = selected
            profile_arn = (selected.get("IamInstanceProfile") or {}).get("Arn")
            profile_name = profile_arn.rsplit("/", 1)[-1] if isinstance(profile_arn, str) else None
            metadata = selected.get("MetadataOptions") or {}
            mappings = selected.get("BlockDeviceMappings") or []
            root = next((item for item in mappings if item.get("DeviceName") == selected.get("RootDeviceName")), None)
            root_id = (root or {}).get("Ebs", {}).get("VolumeId")
            self.instance_arn = self._instance_arn(selected.get("InstanceId"))
            self.result["target"].update({
                "status": "PASS",
                "state": (selected.get("State") or {}).get("Name", "unknown"),
                "instance_type": selected.get("InstanceType", "unknown"),
                "availability_zone": (selected.get("Placement") or {}).get("AvailabilityZone", "unknown"),
                "vpc_match": selected.get("VpcId") == self.network.get("vpc"),
                "public_subnet_match": selected.get("SubnetId") == self.network.get("public"),
                "current_profile_name": profile_name,
                "metadata_tokens_required": metadata.get("HttpTokens") == "required",
                "metadata_endpoint_enabled": metadata.get("HttpEndpoint") == "enabled",
                "metadata_hop_limit": metadata.get("HttpPutResponseHopLimit"),
                "root_volume_matches_private_journal": root_id == self.journal.data.get("root_volume_id"),
            })
            if root_id:
                volumes = self.call([
                    "ec2", "describe-volumes", "--volume-ids", root_id,
                    "--query", "Volumes[].{Encrypted:Encrypted,Type:VolumeType,Size:Size,State:State,AZ:AvailabilityZone}",
                ])
                volume = volumes[0] if isinstance(volumes, list) and len(volumes) == 1 else {}
                self.result["target"]["root_volume"] = {
                    "encrypted": volume.get("Encrypted"),
                    "type": volume.get("Type"),
                    "size_gib": volume.get("Size"),
                    "state": volume.get("State"),
                    "az_match": volume.get("AZ") == self.result["target"]["availability_zone"],
                }
            groups = selected.get("SecurityGroups") or []
            group_ids = [item.get("GroupId") for item in groups if item.get("GroupId")]
            if group_ids:
                permissions = self.call([
                    "ec2", "describe-security-groups", "--group-ids", *group_ids,
                    "--query", "SecurityGroups[].IpPermissions[]",
                ])
                self.initial_group_ids = group_ids
                self.initial_ingress = permissions or []
                self.result["target"]["inbound"] = ingress_summary(permissions)
            associations = self.call([
                "ec2", "describe-iam-instance-profile-associations",
                "--filters", f"Name=instance-id,Values={instance_id}",
                "--query", "IamInstanceProfileAssociations[].{State:State,Arn:IamInstanceProfile.Arn}",
            ])
            self.result["target"]["association_states"] = [
                item.get("State", "unknown") for item in associations or []
            ]
            self.result["target"]["association_profile_names"] = [
                item.get("Arn", "").rsplit("/", 1)[-1]
                for item in associations or []
                if isinstance(item.get("Arn"), str)
            ]
            return True
        except AWSFailure as exc:
            self.result["target"].update({"status": "BLOCKED", "error": safe_error(exc)})
        except Exception as exc:
            self.result["target"].update({"status": "BLOCKED", "error": type(exc).__name__})
        return False

    def _instance_arn(self, instance_id: object) -> str | None:
        if not isinstance(instance_id, str):
            return None
        try:
            identity = self.call(["sts", "get-caller-identity"], timeout=10)
        except AWSFailure as exc:
            return None
        account = identity.get("Account") if isinstance(identity, dict) else None
        if not isinstance(account, str) or not re.fullmatch(r"\d{12}", account):
            return None
        return f"arn:aws:ec2:us-east-1:{account}:instance/{instance_id}"

    def review_role(self) -> None:
        role = self.call([
            "iam", "get-role", "--role-name", ROLE_NAME,
            "--query", "Role.{RoleName:RoleName,Arn:Arn,Trust:AssumeRolePolicyDocument,Boundary:PermissionsBoundary,MaxSessionDuration:MaxSessionDuration}",
        ])
        if not isinstance(role, dict) or role.get("RoleName") != ROLE_NAME:
            raise ValueError("expected LabRole unavailable")
        self.role_arn = role.get("Arn") if isinstance(role.get("Arn"), str) else None
        trust = summarize_document(role.get("Trust"))
        trust_statements = trust.get("statements", [])
        services = sorted({
            service
            for item in trust_statements
            for service in ((item.get("principal") or {}).get("service_principals") or [])
        })
        self.result["role_review"].update({
            "status": "PASS",
            "role_name": ROLE_NAME,
            "trust": trust,
            "trust_service_principals": services,
            "trust_includes_ec2": "ec2.amazonaws.com" in services,
            "permissions_boundary_present": bool(role.get("Boundary")),
            "max_session_duration_seconds": role.get("MaxSessionDuration"),
            "managed_policies": [],
            "inline_policies": [],
            "policy_review_complete": True,
        })
        trust_services_are_ec2_only = bool(trust_statements) and all(
            item.get("effect") == "Allow"
            and (item.get("principal") or {}).get("service_principals") == ["ec2.amazonaws.com"]
            and not (item.get("principal") or {}).get("aws_principal_count")
            and not (item.get("principal") or {}).get("wildcard")
            for item in trust_statements
        )
        self.result["role_review"]["trust_scoped_only_to_ec2"] = trust_services_are_ec2_only
        self.result["role_review"]["trust_service_principal_count"] = len(services)
        # This field describes permission policies, so remove its runtime-specific label from the trust summary.
        trust.pop("beyond_minimal_runtime_scope", None)
        self.result["role_review"]["trust"] = trust
        attached = self.call([
            "iam", "list-attached-role-policies", "--role-name", ROLE_NAME,
            "--query", "AttachedPolicies[].{Name:PolicyName,Arn:PolicyArn}",
        ])
        inline_names = self.call([
            "iam", "list-role-policies", "--role-name", ROLE_NAME,
            "--query", "PolicyNames",
        ])
        attached = attached if isinstance(attached, list) else []
        inline_names = inline_names if isinstance(inline_names, list) else []
        if len(attached) + len(inline_names) > MAX_POLICIES:
            self.result["role_review"]["policy_review_complete"] = False
            self.result["role_review"]["policy_review_error"] = "PolicyCountLimitExceeded"
            attached = attached[:MAX_POLICIES]
            inline_names = inline_names[:max(0, MAX_POLICIES - len(attached))]
        for policy_index, policy in enumerate(attached, start=1):
            name = policy.get("Name")
            arn = policy.get("Arn")
            safe_name = safe_policy_name(name, arn, policy_index)
            summary: dict[str, Any] = {"name": safe_name, "status": "BLOCKED"}
            if not isinstance(arn, str):
                summary["error"] = "PolicyArnUnavailable"
                self.result["role_review"]["policy_review_complete"] = False
                self.result["role_review"]["managed_policies"].append(summary)
                continue
            try:
                policy_info = self.call([
                    "iam", "get-policy", "--policy-arn", arn,
                    "--query", "Policy.{DefaultVersionId:DefaultVersionId,AttachmentCount:AttachmentCount}",
                ])
                version_id = policy_info.get("DefaultVersionId") if isinstance(policy_info, dict) else None
                if not isinstance(version_id, str):
                    raise ValueError("DefaultPolicyVersionUnavailable")
                version = self.call([
                    "iam", "get-policy-version", "--policy-arn", arn,
                    "--version-id", version_id,
                    "--query", "PolicyVersion.Document",
                ])
                summary.update({
                    "status": "PASS",
                    "default_version_id": version_id,
                    "attachment_count": policy_info.get("AttachmentCount"),
                    "document": summarize_document(version),
                })
                if summary["document"].get("status") != "PASS":
                    self.result["role_review"]["policy_review_complete"] = False
            except AWSFailure as exc:
                summary["error"] = safe_error(exc)
                self.result["role_review"]["policy_review_complete"] = False
            except Exception as exc:
                summary["error"] = type(exc).__name__
                self.result["role_review"]["policy_review_complete"] = False
            self.result["role_review"]["managed_policies"].append(summary)
        for policy_index, name in enumerate(inline_names, start=1):
            safe_name = f"inline-policy-{policy_index}"
            summary = {"name": safe_name, "status": "BLOCKED"}
            try:
                result = self.call([
                    "iam", "get-role-policy", "--role-name", ROLE_NAME,
                    "--policy-name", name,
                    "--query", "PolicyDocument",
                ])
                summary.update({"status": "PASS", "document": summarize_document(result)})
            except AWSFailure as exc:
                summary["error"] = safe_error(exc)
                self.result["role_review"]["policy_review_complete"] = False
            self.result["role_review"]["inline_policies"].append(summary)
        boundary = role.get("Boundary")
        if isinstance(boundary, dict) and isinstance(boundary.get("PermissionsBoundaryArn"), str):
            self.result["role_review"]["boundary"] = self.review_boundary(boundary["PermissionsBoundaryArn"])
            if self.result["role_review"]["boundary"].get("status") != "PASS":
                self.result["role_review"]["policy_review_complete"] = False
        elif boundary:
            self.result["role_review"]["boundary"] = {"status": "BLOCKED", "error": "BoundaryArnUnavailable"}
            self.result["role_review"]["policy_review_complete"] = False
        else:
            self.result["role_review"]["boundary"] = {"status": "ABSENT"}
        policies = self.result["role_review"]["managed_policies"] + self.result["role_review"]["inline_policies"]
        self.role_is_broad = not trust_services_are_ec2_only or any(
            item.get("document", {}).get("beyond_minimal_runtime_scope") is True
            for item in policies
        )
        self.result["role_review"]["broad_or_not_least_privilege"] = self.role_is_broad
        self.policy_review_complete = self.result["role_review"]["policy_review_complete"]

    def review_boundary(self, arn: str) -> dict[str, Any]:
        try:
            policy_info = self.call([
                "iam", "get-policy", "--policy-arn", arn,
                "--query", "Policy.DefaultVersionId",
            ])
            if not isinstance(policy_info, str):
                return {"status": "BLOCKED", "error": "DefaultPolicyVersionUnavailable"}
            document = self.call([
                "iam", "get-policy-version", "--policy-arn", arn,
                "--version-id", policy_info,
                "--query", "PolicyVersion.Document",
            ])
            return {"status": "PASS", "document": summarize_document(document)}
        except AWSFailure as exc:
            return {"status": "BLOCKED", "error": safe_error(exc)}

    def review_instance_profile(self) -> None:
        profile = self.call([
            "iam", "get-instance-profile", "--instance-profile-name", PROFILE_NAME,
            "--query", "InstanceProfile.{Name:InstanceProfileName,Roles:Roles[].RoleName}",
        ])
        roles = profile.get("Roles") if isinstance(profile, dict) else None
        roles = roles if isinstance(roles, list) else []
        self.result["profile_review"] = {
            "status": "PASS" if isinstance(profile, dict) and profile.get("Name") == PROFILE_NAME else "BLOCKED",
            "profile_name": PROFILE_NAME,
            "role_names": roles,
            "contains_expected_role": roles == [ROLE_NAME],
        }

    def simulate(self, label: str, principal_arn: str | None, action: str, resource: str, *, context: list[str] | None = None) -> None:
        item: dict[str, Any] = {
            "principal": label,
            "scope": label,
            "action": action,
            "resource_scope_summary": resource_scope(resource),
        }
        if not principal_arn:
            item.update({"status": "BLOCKED", "error": "PrincipalUnavailable"})
            self.result["simulations"].append(item)
            return
        args = [
            "iam", "simulate-principal-policy",
            "--policy-source-arn", principal_arn,
            "--action-names", action,
            "--resource-arns", resource,
            "--query", "EvaluationResults[].{Decision:EvalDecision,MissingContext:MissingContextValues,EvalDecisionDetails:EvalDecisionDetails}",
        ]
        if context:
            args.extend(["--context-entries", *context])
        try:
            values = self.call(args, timeout=20)
            row = values[0] if isinstance(values, list) and values else {}
            details = row.get("EvalDecisionDetails") or {}
            item.update({
                "status": "PASS",
                "decision": row.get("Decision", "NO_RESULT"),
                "missing_context_key_count": len(row.get("MissingContext") or []),
                "decision_sources": sorted(details.keys()),
                "is_live_authorization": False,
            })
        except AWSFailure as exc:
            item.update({"status": "BLOCKED", "error": safe_error(exc), "is_live_authorization": False})
        self.result["simulations"].append(item)

    def run_simulations(self, identity: dict[str, Any]) -> None:
        if self.role_arn:
            # Illustrative ARNs only: the bucket and object do not exist.
            for action in ("s3:GetObject", "s3:PutObject", "s3:DeleteObject"):
                self.simulate("LabRole / reports/* placeholder", self.role_arn, action, SIM_REPORT_OBJECT)
            for action in ("s3:GetObject", "s3:PutObject", "s3:DeleteObject"):
                self.simulate("LabRole / outside-prefix placeholder", self.role_arn, action, SIM_OUTSIDE_OBJECT)
            self.simulate("LabRole / reports/* placeholder", self.role_arn, "s3:DeleteObjectVersion", SIM_REPORT_OBJECT)
            self.simulate("LabRole / bucket placeholder", self.role_arn, "s3:ListBucket", SIM_BUCKET_ARN)
            self.simulate("LabRole / bucket placeholder", self.role_arn, "s3:PutBucketPolicy", SIM_BUCKET_ARN)
            self.simulate("LabRole / bucket placeholder", self.role_arn, "s3:PutBucketVersioning", SIM_BUCKET_ARN)
            self.simulate("LabRole / instance-profile control plane", self.role_arn, "ec2:AssociateIamInstanceProfile", self.instance_arn or "*")
            self.simulate("LabRole / role control plane", self.role_arn, "iam:PassRole", self.role_arn)
            self.simulate("LabRole / role control plane", self.role_arn, "iam:AttachRolePolicy", self.role_arn)
            self.simulate("LabRole / volume control plane", self.role_arn, "ec2:CreateVolume", "*")
            self.simulate("LabRole / snapshot control plane", self.role_arn, "ec2:CreateSnapshot", "*")
        self.assess_runtime_simulations()
        self.operator_role_arn = iam_role_arn_from_sts(identity.get("Arn"))
        self.simulate(
            "student operator / exact instance",
            self.operator_role_arn,
            "ec2:AssociateIamInstanceProfile",
            self.instance_arn or "*",
        )
        self.simulate(
            "student operator / LabRole pass-role",
            self.operator_role_arn,
            "iam:PassRole",
            self.role_arn or "*",
            context=["ContextKeyName=iam:PassedToService,ContextKeyValues=ec2.amazonaws.com,ContextKeyType=string"],
        )

    def assess_runtime_simulations(self) -> None:
        runtime = [item for item in self.result["simulations"] if str(item.get("principal", "")).startswith("LabRole /")]
        by_key = {(item.get("action"), item.get("scope")): item for item in runtime}
        intended = [
            by_key.get((action, "LabRole / reports/* placeholder"), {}).get("decision") == "allowed"
            for action in ("s3:GetObject", "s3:PutObject", "s3:DeleteObject")
        ]
        negative = [
            by_key.get((action, "LabRole / outside-prefix placeholder"), {}).get("decision") in {"implicitDeny", "explicitDeny"}
            for action in ("s3:GetObject", "s3:PutObject", "s3:DeleteObject")
        ]
        negative.extend(
            by_key.get((action, scope), {}).get("decision") in {"implicitDeny", "explicitDeny"}
            for action, scope in (
                ("s3:DeleteObjectVersion", "LabRole / reports/* placeholder"),
                ("s3:ListBucket", "LabRole / bucket placeholder"),
                ("s3:PutBucketPolicy", "LabRole / bucket placeholder"),
                ("s3:PutBucketVersioning", "LabRole / bucket placeholder"),
                ("ec2:AssociateIamInstanceProfile", "LabRole / instance-profile control plane"),
                ("iam:PassRole", "LabRole / role control plane"),
                ("iam:AttachRolePolicy", "LabRole / role control plane"),
                ("ec2:CreateVolume", "LabRole / volume control plane"),
                ("ec2:CreateSnapshot", "LabRole / snapshot control plane"),
            )
        )
        complete = bool(runtime) and all(item.get("status") == "PASS" for item in runtime)
        unexpected_allow = any(item.get("decision") == "allowed" for item in runtime if item not in [
            by_key.get((action, "LabRole / reports/* placeholder"))
            for action in ("s3:GetObject", "s3:PutObject", "s3:DeleteObject")
        ])
        self.role_simulation_gate_pass = complete and all(intended) and all(negative) and not unexpected_allow
        self.result["role_review"]["resource_specific_simulation"] = {
            "status": "COMPLETE" if complete else "PARTIAL",
            "intended_reports_actions_allowed": all(intended),
            "outside_prefix_and_control_plane_denied": all(negative),
            "unexpected_allow_observed": unexpected_allow,
            "association_gate_pass": self.role_simulation_gate_pass,
        }
        if unexpected_allow:
            self.role_is_broad = True
            self.result["role_review"]["broad_or_not_least_privilege"] = True

    def associate_if_permitted(self) -> None:
        association = self.result["association"]
        current = self.result.get("target", {}).get("current_profile_name")
        states = self.result.get("target", {}).get("association_states") or []
        profiles = self.result.get("target", {}).get("association_profile_names") or []
        if current == PROFILE_NAME and profiles == [PROFILE_NAME] and states == ["associated"]:
            association.update({"status": "PASS", "result": "already-associated-and-verified", "changed_by_phase": False})
            return
        if current or profiles or states:
            association.update({"status": "BLOCKED", "reason": "unexpected-existing-profile-association"})
            return
        if self.result.get("target", {}).get("state") != "stopped":
            association.update({"status": "BLOCKED", "reason": "instance-not-stopped"})
            return
        target = self.result.get("target", {})
        if not (
            target.get("vpc_match") is True
            and target.get("public_subnet_match") is True
            and target.get("root_volume_matches_private_journal") is True
            and target.get("metadata_tokens_required") is True
            and target.get("metadata_endpoint_enabled") is True
            and target.get("inbound", {}).get("ssh_only_single_ipv4_32") is True
        ):
            association.update({"status": "BLOCKED", "reason": "target_baseline_mismatch"})
            return
        if not self.result.get("profile_review", {}).get("contains_expected_role"):
            association.update({"status": "BLOCKED", "reason": "profile-role-mismatch"})
            return
        if not self.result.get("role_review", {}).get("trust_includes_ec2"):
            association.update({"status": "BLOCKED", "reason": "role-trust-not-approved-for-ec2"})
            return
        if self.role_is_broad:
            association.update({
                "status": "BLOCKED",
                "reason": "preexisting-role-is-broader-than-runtime-design",
                "instructor_exception_recorded": False,
                "policy_review_complete": self.policy_review_complete,
            })
            return
        if not self.policy_review_complete:
            association.update({"status": "BLOCKED", "reason": "role-policy-review-incomplete"})
            return
        if not self.role_simulation_gate_pass:
            association.update({"status": "BLOCKED", "reason": "runtime_scope_simulation_did_not_pass"})
            return
        if not all((self.instance, self.journal, self.role_arn, self.instance_arn)):
            association.update({"status": "BLOCKED", "reason": "verified-target-context-unavailable"})
            return
        instance_id = self.journal.data.get("instance_id")
        try:
            self.call([
                "ec2", "associate-iam-instance-profile",
                "--instance-id", instance_id,
                "--iam-instance-profile", f"Name={PROFILE_NAME}",
                "--dry-run",
            ], dry=True, timeout=20)
            association["dry_run"] = "PASS"
        except AWSFailure as exc:
            association.update({"status": "BLOCKED", "reason": "dry-run-denied-or-failed", "error": safe_error(exc)})
            return
        try:
            value = self.call([
                "ec2", "associate-iam-instance-profile",
                "--instance-id", instance_id,
                "--iam-instance-profile", f"Name={PROFILE_NAME}",
            ], timeout=20)
            data = value.get("IamInstanceProfileAssociation", {}) if isinstance(value, dict) else {}
            association.update({
                "write_response": "PASS",
                "write_response_state": data.get("State", "unknown"),
                "changed_by_phase": True,
            })
        except AWSFailure as exc:
            code = safe_error(exc)
            association.update({"status": "BLOCKED", "reason": "association-write-failed", "error": code})
            if code == "Timeout":
                self.reconcile_association()
            return
        self.poll_association()

    def reconcile_association(self) -> list[dict[str, Any]]:
        try:
            rows = self.call([
                "ec2", "describe-iam-instance-profile-associations",
                "--filters", f"Name=instance-id,Values={self.journal.data.get('instance_id')}",
                "--query", "IamInstanceProfileAssociations[].{State:State,Arn:IamInstanceProfile.Arn}",
            ])
        except AWSFailure:
            return []
        return rows if isinstance(rows, list) else []

    def poll_association(self) -> None:
        deadline = time.monotonic() + 60
        observed: list[dict[str, Any]] = []
        while time.monotonic() < deadline:
            observed = self.reconcile_association()
            matching = [
                item for item in observed
                if isinstance(item.get("Arn"), str)
                and item["Arn"].rsplit("/", 1)[-1] == PROFILE_NAME
            ]
            if len(matching) == 1 and matching[0].get("State") == "associated":
                break
            if any(item.get("State") in ("failed", "disassociated") for item in matching):
                break
            self.sleeper(3)
        matching = [
            item for item in observed
            if isinstance(item.get("Arn"), str)
            and item["Arn"].rsplit("/", 1)[-1] == PROFILE_NAME
        ]
        verified = False
        stopped_verified = False
        metadata_unchanged = False
        root_unchanged = False
        ingress_unchanged = False
        try:
            rows = self.call([
                "ec2", "describe-instances", "--instance-ids", self.journal.data.get("instance_id"),
                "--query", "Reservations[].Instances[]",
            ])
            fresh = select_owned_instance(
                rows,
                instance_id=self.journal.data.get("instance_id"),
                run_id=self.journal.data.get("run_id"),
            )
            fresh_profile = (fresh or {}).get("IamInstanceProfile") or {}
            profile_arn = fresh_profile.get("Arn")
            profile_name = profile_arn.rsplit("/", 1)[-1] if isinstance(profile_arn, str) else None
            metadata = (fresh or {}).get("MetadataOptions") or {}
            root_mappings = (fresh or {}).get("BlockDeviceMappings") or []
            root_devices = [
                item.get("Ebs", {}).get("VolumeId")
                for item in root_mappings
                if item.get("DeviceName") == (fresh or {}).get("RootDeviceName")
            ]
            fresh_group_ids = [
                item.get("GroupId")
                for item in (fresh or {}).get("SecurityGroups", [])
                if item.get("GroupId")
            ]
            ingress_unchanged = False
            if fresh_group_ids == self.initial_group_ids and fresh_group_ids:
                permissions = self.call([
                    "ec2", "describe-security-groups", "--group-ids", *fresh_group_ids,
                    "--query", "SecurityGroups[].IpPermissions[]",
                ])
                ingress_unchanged = json.dumps(permissions or [], sort_keys=True) == json.dumps(self.initial_ingress or [], sort_keys=True)
            root_unchanged = len(root_devices) == 1 and root_devices[0] == self.journal.data.get("root_volume_id")
            if root_unchanged:
                fresh_volumes = self.call([
                    "ec2", "describe-volumes", "--volume-ids", root_devices[0],
                    "--query", "Volumes[].{Encrypted:Encrypted,Type:VolumeType,Size:Size,State:State,AZ:AvailabilityZone}",
                ])
                volume = fresh_volumes[0] if isinstance(fresh_volumes, list) and len(fresh_volumes) == 1 else {}
                old_volume = self.result["target"].get("root_volume", {})
                root_unchanged = bool(
                    volume.get("Encrypted") == old_volume.get("encrypted")
                    and volume.get("Type") == old_volume.get("type")
                    and volume.get("Size") == old_volume.get("size_gib")
                    and volume.get("State") == old_volume.get("state")
                    and volume.get("AZ") == self.result["target"].get("availability_zone")
                )
            stopped_verified = bool(fresh and (fresh.get("State") or {}).get("Name") == "stopped")
            metadata_unchanged = bool(
                fresh
                and metadata.get("HttpTokens") == "required"
                and metadata.get("HttpEndpoint") == "enabled"
                and metadata.get("HttpPutResponseHopLimit") == self.result["target"].get("metadata_hop_limit")
            )
            verified = bool(
                fresh
                and profile_name == PROFILE_NAME
                and stopped_verified
                and metadata_unchanged
                and root_unchanged
                and ingress_unchanged
            )
        except AWSFailure as exc:
            self.result["association"]["independent_read_error"] = safe_error(exc)
        self.result["association"].update({
            "status": "PASS" if verified and len(matching) == 1 and matching[0].get("State") == "associated" else "PARTIAL",
            "result": "associated-and-independently-verified" if verified else "association-not-fully-verified",
            "association_states": [item.get("State", "unknown") for item in observed],
            "profile_names": [item["Arn"].rsplit("/", 1)[-1] for item in observed if isinstance(item.get("Arn"), str)],
            "instance_still_stopped": stopped_verified,
            "metadata_unchanged": metadata_unchanged,
            "security_group_ingress_unchanged": bool(ingress_unchanged),
            "root_volume_unchanged": bool(root_unchanged),
            "changed_by_phase": True,
        })

    def run(self) -> dict[str, Any]:
        try:
            self.aws.require_history_disabled()
            self.aws.identity()
            identity = self.call(["sts", "get-caller-identity"], timeout=10)
            self.result["identity"] = {"status": "PASS", "role": EXPECTED_CLI_ROLE}
        except AWSFailure as exc:
            self.result["identity"] = {"status": "BLOCKED", "error": safe_error(exc)}
            self.result["outcome"] = "BLOCKED"
            return self.result
        if not self.load_private_target():
            self.result["outcome"] = "BLOCKED"
            return self.result
        try:
            self.review_role()
            self.review_instance_profile()
        except AWSFailure as exc:
            self.result["role_review"]["policy_review_complete"] = False
            self.policy_review_complete = False
            self.result["role_review"].setdefault("status", "BLOCKED")
            self.result["role_review"].setdefault("error", safe_error(exc))
            self.result["outcome"] = "PARTIAL"
            return self.result
        self.run_simulations(identity if isinstance(identity, dict) else {})
        self.associate_if_permitted()
        self.result["outcome"] = (
            "PASS" if self.result["association"].get("status") == "PASS" else "PARTIAL"
        )
        return self.result


def main() -> int:
    audit = IAMPhase02(AWS())
    try:
        result = audit.run()
    except AWSFailure as exc:
        result = audit.result
        result["outcome"] = "PARTIAL"
        result["fatal_error"] = safe_error(exc)
    except Exception as exc:
        result = audit.result
        result["outcome"] = "PARTIAL"
        result["fatal_error"] = type(exc).__name__
    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "outcome": result.get("outcome"),
        "association_status": result.get("association", {}).get("status"),
        "evidence_saved": True,
        "api_call_count": len(result.get("api_calls", [])),
    }, sort_keys=True))
    return 0 if result["outcome"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
