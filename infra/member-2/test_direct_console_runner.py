"""Mock-only regressions for the bounded direct-console recovery runner."""
import json
import io
import pathlib
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from compute_aws import AWSFailure
from compute_runtime import Blocked
import direct_console_runner as runner

GROUP = "sg-synthetic"
SSH_ID = "sgr-ssh-synthetic"
EIC_ID = "sgr-eic-synthetic"
PREFIX_ID = "pl-synthetic"
OLD = "198.51.100.10/32"
CURRENT = "203.0.113.8/32"
DESCRIPTION = "phase03-eic-synthetic"


def ssh_rule(cidr=OLD, rule_id=SSH_ID):
    return {"SecurityGroupRuleId": rule_id, "GroupId": GROUP, "IsEgress": False,
            "IpProtocol": "tcp", "FromPort": 22, "ToPort": 22, "CidrIpv4": cidr}


def eic_rule(rule_id=EIC_ID, prefix=PREFIX_ID, description=DESCRIPTION):
    return {"SecurityGroupRuleId": rule_id, "GroupId": GROUP, "IsEgress": False,
            "IpProtocol": "tcp", "FromPort": 22, "ToPort": 22,
            "PrefixListId": prefix, "Description": description}


class Journal:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.data = {"instance_id": "i-synthetic", "group_id": GROUP,
                     "run_id": "run-synthetic", "temporary_eic_rule_ids": []}
        self.events = []

    def event(self, *args, **kwargs):
        self.events.append((args, kwargs))

    def save(self):
        return None


class FakeAWS:
    def __init__(self, ingress=None, state="stopped"):
        self.ingress = list(ingress or [ssh_rule()])
        self.state = state
        self.operations = []

    def require_history_disabled(self):
        return None

    def identity(self):
        return None

    def call(self, args, *, dry=False, timeout=30):
        op = args[1]
        self.operations.append((op, dry))
        if dry:
            return None
        if op == "describe-security-group-rules":
            if "--security-group-rule-ids" in args:
                rid = args[args.index("--security-group-rule-ids") + 1]
                rows = [x for x in self.ingress if x["SecurityGroupRuleId"] == rid]
                if not rows:
                    raise AWSFailure("InvalidSecurityGroupRuleId.NotFound")
                return rows
            return list(self.ingress)
        if op == "modify-security-group-rules":
            changes = json.loads(args[args.index("--security-group-rules") + 1])
            for change in changes:
                rid = change["SecurityGroupRuleId"]
                row = next(x for x in self.ingress if x["SecurityGroupRuleId"] == rid)
                row.update(change["SecurityGroupRule"])
            return {"Return": True}
        if op == "authorize-security-group-ingress":
            permission = args[args.index("--ip-permissions") + 1]
            import re
            prefix = re.search(r"PrefixListId=([^,}]+)", permission).group(1)
            description = re.search(r"Description=([^\]}]+)", permission).group(1)
            created = eic_rule(prefix=prefix, description=description)
            self.ingress.append(created)
            return {"SecurityGroupRules": [created]}
        if op == "revoke-security-group-ingress":
            rid = args[args.index("--security-group-rule-ids") + 1]
            self.ingress = [x for x in self.ingress if x["SecurityGroupRuleId"] != rid]
            return {"Return": True}
        if op == "start-instances":
            self.state = "running"
            return {"StartingInstances": []}
        if op == "stop-instances":
            self.state = "stopped"
            return {"StoppingInstances": []}
        raise AssertionError(op)


class DirectConsoleRunnerTests(unittest.TestCase):
    def test_fingerprint_handoff_allows_30_minutes_and_keeps_cleanup_reserve(self):
        now = 100.0
        self.assertEqual(runner.fingerprint_handoff_deadline(now + 3600, now), now + 1800)
        self.assertLessEqual(runner.fingerprint_handoff_deadline(now + 2400, now), now + 2100)

    def test_fingerprint_evidence_accepts_exact_schema_and_utf8_without_bom(self):
        fingerprint = "SHA256:" + "A" * 43
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "fingerprint.json"
            path.write_text(json.dumps({"fingerprint": fingerprint,
                "browser_session_closed": True}), encoding="utf-8")
            with patch.object(runner, "key_acl_restrictive", return_value=True):
                self.assertEqual(runner.validate_fingerprint_evidence(path), fingerprint)

    def test_fingerprint_evidence_accepts_optional_base64_padding(self):
        fingerprint = "SHA256:" + "A" * 43 + "="
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "fingerprint.json"
            path.write_text(json.dumps({"fingerprint": fingerprint,
                "browser_session_closed": True}), encoding="utf-8")
            with patch.object(runner, "key_acl_restrictive", return_value=True):
                self.assertEqual(runner.validate_fingerprint_evidence(path), fingerprint[:-1])

    def test_fingerprint_evidence_rejects_malformed_json_schema_bom_and_format(self):
        documents = (
            b'{"fingerprint":"' + b"A" * 81 + b'":true}',
            json.dumps({"fingerprint": "SHA256:" + "A" * 43,
                        "browser_session_closed": False}).encode("utf-8"),
            json.dumps({"fingerprint": "SHA256:bad",
                        "browser_session_closed": True}).encode("utf-8"),
            b"\xef\xbb\xbf" + json.dumps({"fingerprint": "SHA256:" + "A" * 43,
                        "browser_session_closed": True}).encode("utf-8"),
        )
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner, "key_acl_restrictive", return_value=True):
            path = pathlib.Path(tmp) / "fingerprint.json"
            for raw in documents:
                with self.subTest(raw_length=len(raw)):
                    path.write_bytes(raw)
                    with self.assertRaises(Blocked):
                        runner.validate_fingerprint_evidence(path)

    def test_fingerprint_evidence_rejects_unrestricted_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "fingerprint.json"
            path.write_text(json.dumps({"fingerprint": "SHA256:" + "A" * 43,
                "browser_session_closed": True}), encoding="utf-8")
            with patch.object(runner, "key_acl_restrictive", return_value=False):
                with self.assertRaises(Blocked):
                    runner.validate_fingerprint_evidence(path)

    def test_manual_handoff_prints_powerShell51_script_command_without_fingerprint(self):
        fingerprint = "SHA256:" + "A" * 43
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "phase03-guest-fingerprint-000000000001.json"
            path.write_text(json.dumps({"fingerprint": fingerprint,
                "browser_session_closed": True}), encoding="utf-8")
            output = io.StringIO()
            with patch.object(runner, "key_acl_restrictive", return_value=True), \
                 patch.object(runner.time, "monotonic", return_value=0), \
                 redirect_stdout(output):
                self.assertEqual(runner.manual_fp(path, 1), fingerprint)
            printed = output.getvalue()
            self.assertIn("WindowsPowerShell\\v1.0\\powershell.exe", printed)
            self.assertIn("-NoProfile -ExecutionPolicy Bypass -File", printed)
            self.assertIn("write-phase03-fingerprint.ps1", printed)
            self.assertNotIn(fingerprint, printed)

    def test_baseline_and_temporary_source_require_exact_single_ssh_rule(self):
        self.assertEqual(runner.validate_ingress_stage([ssh_rule()], GROUP, "baseline", cidr=OLD)["ssh"]["SecurityGroupRuleId"], SSH_ID)
        self.assertEqual(runner.validate_ingress_stage([ssh_rule(CURRENT)], GROUP, "temporary_source", cidr=CURRENT)["ssh"]["CidrIpv4"], CURRENT)

    def test_two_rule_eic_stage_is_order_independent_and_checks_ids(self):
        rows = [ssh_rule(CURRENT), eic_rule()]
        for order in (rows, list(reversed(rows))):
            found = runner.validate_ingress_stage(order, GROUP, "eic_active", cidr=CURRENT,
                ssh_rule_id=SSH_ID, prefix_list_id=PREFIX_ID,
                eic_description=DESCRIPTION, eic_rule_id=EIC_ID)
            self.assertEqual(found["eic"]["SecurityGroupRuleId"], EIC_ID)

    def test_stage_validator_rejects_missing_wrong_and_extra_rules(self):
        valid = [ssh_rule(CURRENT), eic_rule()]
        invalid = [
            [ssh_rule(CURRENT)],
            [ssh_rule(CURRENT), eic_rule(prefix="pl-wrong")],
            [ssh_rule(CURRENT), eic_rule(description="wrong-description")],
            [ssh_rule(CURRENT), {**eic_rule(), "ToPort": 23}],
            [ssh_rule(CURRENT), eic_rule(), {**ssh_rule(), "SecurityGroupRuleId": "sgr-extra"}],
            [{**ssh_rule(CURRENT), "CidrIpv4": "0.0.0.0/0"}, eic_rule()],
            [ssh_rule(CURRENT), {**eic_rule(), "IpProtocol": "-1"}],
            [ssh_rule(CURRENT), eic_rule(rule_id="sgr-wrong")],
        ]
        for rows in invalid:
            with self.subTest(rows=rows), self.assertRaises(Blocked):
                runner.validate_ingress_stage(rows, GROUP, "eic_active", cidr=CURRENT,
                    ssh_rule_id=SSH_ID, prefix_list_id=PREFIX_ID,
                    eic_description=DESCRIPTION, eic_rule_id=EIC_ID)
        for stage, rows in (("baseline", [ssh_rule(), eic_rule()]),
                            ("temporary_source", [ssh_rule(CURRENT), eic_rule()])):
            with self.subTest(stage=stage), self.assertRaises(Blocked):
                runner.validate_ingress_stage(rows, GROUP, stage,
                    cidr=OLD if stage == "baseline" else CURRENT)

    def test_revoked_rule_notfound_requires_group_level_confirmation(self):
        aws = FakeAWS([ssh_rule()])
        self.assertIsNone(runner.rule(aws, EIC_ID, GROUP))
        self.assertTrue(any(op == "describe-security-group-rules" and not dry for op, dry in aws.operations))

    def test_notfound_disagreement_with_group_list_fails_closed(self):
        class TargetedNotFound(FakeAWS):
            def call(self, args, **kwargs):
                if args[1] == "describe-security-group-rules" and "--security-group-rule-ids" in args:
                    self.operations.append((args[1], kwargs.get("dry", False)))
                    raise AWSFailure("InvalidSecurityGroupRuleId.NotFound")
                return super().call(args, **kwargs)
        aws = TargetedNotFound([ssh_rule(), eic_rule()])
        with self.assertRaises(Blocked):
            runner.rule(aws, EIC_ID, GROUP)

    def test_retry_reconciles_journaled_two_rule_state_before_start(self):
        aws = FakeAWS([ssh_rule(CURRENT), eic_rule()], state="stopped")
        with tempfile.TemporaryDirectory() as tmp:
            j = Journal(pathlib.Path(tmp) / "journal.json")
            j.data.update(temporary_ssh_source={"SecurityGroupRuleId": SSH_ID,
                "original_cidr": OLD, "temporary_cidr": CURRENT, "current_cidr": CURRENT,
                "original_description": "", "state": "temporary_current_source"},
                temporary_eic_prefix_list_id=PREFIX_ID,
                temporary_eic_description=DESCRIPTION,
                temporary_eic_rule_ids=[EIC_ID])
            with patch.object(runner, "describe_owned", return_value={"State": {"Name": "stopped"}}), \
                 patch.object(runner, "owned_group", return_value={"IpPermissions": []}), \
                 patch.object(runner, "exact_ssh_ingress", return_value=True):
                row = runner.reconcile_retry_state(aws, j, {}, OLD)
            self.assertEqual(row["State"]["Name"], "stopped")
            self.assertEqual(aws.ingress, [ssh_rule()])
            self.assertTrue(any(op == "revoke-security-group-ingress" for op, dry in aws.operations))
            self.assertTrue(any(op == "modify-security-group-rules" for op, dry in aws.operations))

    def test_retry_reconciliation_refuses_unjournaled_extra_ingress_without_writes(self):
        aws = FakeAWS([ssh_rule(), eic_rule()])
        with tempfile.TemporaryDirectory() as tmp:
            j = Journal(pathlib.Path(tmp) / "journal.json")
            with patch.object(runner, "describe_owned", return_value={"State": {"Name": "stopped"}}):
                with self.assertRaises(Blocked):
                    runner.reconcile_retry_state(aws, j, {}, OLD)
        self.assertFalse(any(op in ("modify-security-group-rules", "revoke-security-group-ingress", "start-instances") and not dry
                             for op, dry in aws.operations))

    def test_report_writer_exception_is_captured_after_cleanup_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            j = Journal(pathlib.Path(tmp) / "journal.json")
            result = {"outcome": "BLOCKED", "checks": {"strict_ssh": "NOT_RUN"},
                      "cleanup": {"instance_stopped": True}}
            path = pathlib.Path(tmp) / "result.json"
            with patch.object(runner, "save", wraps=runner.save):
                result = runner.persist_phase_result(result, j, path,
                    lambda _: (_ for _ in ()).throw(NameError("simulated report regression")))
            self.assertEqual(result["report_error"], "NameError")
            self.assertTrue(path.exists())
            self.assertEqual(j.data["state"], "stopped")

    def _run_mocked_phase03(self, *, browser_error=None, report_error=False, initial_state="stopped"):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            source_path = tmp_path / "ssh-cidr.txt"
            source_path.write_text(OLD, encoding="utf-8")
            aws = FakeAWS([ssh_rule()], state=initial_state)
            j = Journal(tmp_path / "journal.json")
            def row(*_args, **_kwargs):
                return {"State": {"Name": aws.state}, "PublicIpAddress": "198.51.100.20"}
            def browser_handoff(*_args, **_kwargs):
                runner.validate_ingress_stage(aws.ingress, GROUP, "eic_active", cidr=CURRENT,
                    ssh_rule_id=SSH_ID, prefix_list_id=PREFIX_ID,
                    eic_description=next(x["Description"] for x in aws.ingress if x.get("PrefixListId")),
                    eic_rule_id=next(x["SecurityGroupRuleId"] for x in aws.ingress if x.get("PrefixListId")))
                self.assertEqual(aws.state, "running")
                if browser_error:
                    raise Blocked(browser_error)
                return "SHA256:" + "A" * 43
            patches = [
                patch.object(runner, "SOURCE", source_path),
                patch.object(runner, "EVIDENCE", tmp_path / "evidence"),
                patch.object(runner, "REPORTS", tmp_path / "reports"),
                patch.object(runner, "current_cidr", return_value=CURRENT),
                patch.object(runner, "eic_prefix", return_value=PREFIX_ID),
                patch.object(runner, "key_acl_restrictive", return_value=True),
                patch.object(runner, "match_key_pair"),
                patch.object(runner, "describe_owned", side_effect=row),
                patch.object(runner, "owned_group", return_value={"IpPermissions": []}),
                patch.object(runner, "exact_ssh_ingress", return_value=True),
                patch.object(runner, "wait_for_instance_health", return_value={"health": {"readiness": "ok"}}),
                patch.object(runner, "manual_fp", side_effect=browser_handoff),
                patch.object(runner, "trusted_known_host", return_value=True),
                patch.object(runner, "verify_instance", return_value="198.51.100.20"),
                patch.object(runner, "ssh_bootstrap", return_value={"OS": "al2023", "DOCKER_ACTIVE": "yes"}),
                patch.object(runner, "stop_owned", side_effect=lambda *_a, **_kw: setattr(aws, "state", "stopped")),
                patch.object(runner, "volume_ok", return_value=True),
            ]
            for item in patches:
                item.start()
            try:
                if report_error:
                    with patch.object(runner, "write_p03", side_effect=NameError("report regression")):
                        result = runner.phase03(aws, j, {}, {"ImageId": "ami-synthetic"})
                else:
                    result = runner.phase03(aws, j, {}, {"ImageId": "ami-synthetic"})
            finally:
                for item in reversed(patches):
                    item.stop()
            return result, aws, j

    def test_complete_mocked_phase03_start_handoff_ssh_cleanup_path(self):
        result, aws, _ = self._run_mocked_phase03()
        self.assertEqual(result["outcome"], "PASS")
        self.assertEqual(result["checks"]["browser_host_identity"], "PASS")
        self.assertEqual(result["checks"]["strict_ssh"], "PASS")
        self.assertEqual(aws.state, "stopped")
        self.assertEqual(aws.ingress, [ssh_rule()])
        self.assertEqual(sum(op == "start-instances" and not dry for op, dry in aws.operations), 1)
        self.assertTrue(any(op == "revoke-security-group-ingress" and not dry for op, dry in aws.operations))

    def test_running_instance_does_not_issue_redundant_start(self):
        result, aws, _ = self._run_mocked_phase03(initial_state="running")
        self.assertEqual(result["checks"]["start"], "NOT_NEEDED_ALREADY_RUNNING")
        self.assertFalse(any(op == "start-instances" and not dry for op, dry in aws.operations))
        self.assertEqual(aws.state, "stopped")

    def test_handoff_and_report_failures_still_cleanup_and_stop(self):
        result, aws, _ = self._run_mocked_phase03(browser_error="mock handoff unavailable", report_error=True)
        self.assertEqual(result["outcome"], "BLOCKED")
        self.assertEqual(result["report_error"], "NameError")
        self.assertTrue(result["cleanup"]["temporary_eic_rule_absent"])
        self.assertTrue(result["cleanup"]["original_ssh_source_restored"])
        self.assertTrue(result["cleanup"]["instance_stopped"])
        self.assertEqual(aws.state, "stopped")
        self.assertEqual(aws.ingress, [ssh_rule()])

    def test_phase04_mocked_network_checks_controlled_probes_and_cleanup(self):
        class NetworkAWS(FakeAWS):
            def call(self, args, **kwargs):
                op = args[1]
                if op in ("describe-vpcs", "describe-vpc-attribute", "describe-subnets",
                          "describe-internet-gateways", "describe-route-tables",
                          "describe-security-groups", "describe-network-acls",
                          "describe-nat-gateways", "describe-addresses"):
                    self.operations.append((op, kwargs.get("dry", False)))
                    if op == "describe-vpcs": return {"VpcId": "vpc-synthetic"}
                    if op == "describe-vpc-attribute":
                        key = "EnableDnsSupport" if args[-1] == "enableDnsSupport" else "EnableDnsHostnames"
                        return {key: {"Value": True}}
                    if op == "describe-internet-gateways": return [{"InternetGatewayId": "igw-synthetic"}]
                    if op == "describe-nat-gateways": return []
                    if op == "describe-addresses": return []
                    return []
                return super().call(args, **kwargs)
        aws = NetworkAWS([ssh_rule()], state="stopped")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            source_path = tmp_path / "ssh-cidr.txt"
            source_path.write_text(OLD, encoding="utf-8")
            manifest = tmp_path / "manifest.json"
            manifest.write_text("{}", encoding="utf-8")
            journal = Journal(tmp_path / "journal.json")
            journal.data["temporary_eic_rule_ids"] = []
            names = ("vpc_identity_cidr_state_tags", "dns_support_and_hostnames", "exactly_two_subnets",
                     "public_subnet", "private_subnet", "gateway_owned_and_attached", "three_project_route_tables",
                     "public_route_and_association", "private_local_only_and_association", "main_route_local_only",
                     "only_inherent_default_network_acl")
            patches = [
                patch.object(runner, "SOURCE", source_path),
                patch.object(runner, "MANIFEST", manifest),
                patch.object(runner, "EVIDENCE", tmp_path / "evidence"),
                patch.object(runner, "REPORTS", tmp_path / "reports"),
                patch.object(runner, "current_cidr", return_value=OLD),
                patch.object(runner, "key_acl_restrictive", return_value=True),
                patch.object(runner, "match_key_pair"),
                patch.object(runner, "describe_owned", side_effect=lambda *_a, **_kw: {"State": {"Name": aws.state}}),
                patch.object(runner, "owned_group", return_value={"IpPermissions": []}),
                patch.object(runner, "exact_ssh_ingress", return_value=True),
                patch.object(runner, "network_ids", return_value={"vpc": "vpc-synthetic", "public": "subnet-pub", "private": "subnet-priv", "igw": "igw-synthetic"}),
                patch.object(runner.validate, "evaluate", return_value={name: True for name in names}),
                patch.object(runner, "wait_for_instance_health", return_value={"health": {"readiness": "ok"}}),
                patch.object(runner, "verify_instance", return_value="198.51.100.20"),
                patch.object(runner, "ssh_bootstrap", return_value={"OS": "al2023", "DOCKER_ACTIVE": "yes"}),
                patch.object(runner, "listeners", side_effect=[{"status": "PASS", "5432_listening": False, "8001_listening": False},
                    {"status": "PASS", "5432_listening": True, "8001_listening": True}]),
                patch.object(runner, "start_probe_listeners", return_value=({"status": "PASS", "5432_listening": True, "8001_listening": True}, 321)),
                patch.object(runner, "stop_probe_listeners", return_value=True),
                patch.object(runner, "port_probe", side_effect=lambda _ip, _port: "TIMEOUT"),
                patch.object(runner, "stop_owned", side_effect=lambda *_a, **_kw: setattr(aws, "state", "stopped")),
                patch.object(runner, "volume_ok", return_value=True),
            ]
            for item in patches: item.start()
            try:
                result = runner.phase04(aws, journal, {}, {"ImageId": "ami-synthetic"}, tmp_path / "known_hosts")
            finally:
                for item in reversed(patches): item.stop()
        self.assertEqual(result["outcome"], "PASS")
        self.assertTrue(result["checks"]["controlled_sg_enforcement_evidence"])
        self.assertEqual(result["probe_method"]["timeout_seconds"], 4)
        self.assertTrue(result["cleanup"]["temporary_control_listeners_removed"])
        self.assertEqual(aws.state, "stopped")


if __name__ == "__main__":
    unittest.main()
