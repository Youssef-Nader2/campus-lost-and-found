import json
import unittest

from iam_phase02 import (
    IAMPhase02,
    iam_role_arn_from_sts,
    policy_document,
    resource_scope,
    safe_policy_name,
    summarize_document,
)


class IAMPhase02SummaryTests(unittest.TestCase):
    def test_scoped_reports_prefix_is_not_misclassified_as_broad(self):
        document = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
                    "Resource": "arn:aws:s3:::synthetic-bucket/reports/*",
                }
            ],
        }
        summary = summarize_document(document)
        self.assertFalse(summary["beyond_minimal_runtime_scope"])
        self.assertEqual(summary["statements"][0]["resource_scopes"][0]["kind"], "s3-reports-prefix")
        self.assertNotIn("synthetic-bucket", json.dumps(summary))

    def test_wildcard_s3_and_outside_prefix_permissions_are_broad(self):
        documents = [
            {"Statement": {"Effect": "Allow", "Action": "s3:*", "Resource": "*"}},
            {"Statement": {"Effect": "Allow", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::synthetic-bucket/*"}},
            {"Statement": {"Effect": "Allow", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::synthetic-bucket/private/*"}},
        ]
        for document in documents:
            with self.subTest(document=document):
                self.assertTrue(summarize_document(document)["beyond_minimal_runtime_scope"])
        self.assertTrue(summarize_document({"Statement": {"Effect": "Allow", "Action": "s3:GetObject", "Resource": "*"}})["beyond_minimal_runtime_scope"])

    def test_condition_summary_records_keys_and_types_not_values(self):
        document = {
            "Statement": {
                "Effect": "Allow",
                "Action": "s3:GetObject",
                "Resource": "arn:aws:s3:::synthetic-bucket/reports/*",
                "Condition": {"StringEquals": {"aws:RequestedRegion": "us-east-1", "aws:SecureTransport": ["true"]}},
            }
        }
        encoded = json.dumps(summarize_document(document))
        self.assertIn("aws:RequestedRegion", encoded)
        self.assertIn("aws:SecureTransport", encoded)
        self.assertNotIn('"us-east-1"', encoded)
        self.assertNotIn('"true"', encoded)

    def test_policy_document_decodes_json_and_percent_encoded_json(self):
        expected = {"Statement": {"Effect": "Deny", "Action": "s3:DeleteObjectVersion", "Resource": "*"}}
        self.assertEqual(policy_document(expected), expected)
        self.assertEqual(policy_document("%7B%22Statement%22%3A%7B%22Effect%22%3A%22Deny%22%7D%7D"), {"Statement": {"Effect": "Deny"}})
        self.assertIsNone(policy_document("not-json"))

    def test_sts_role_arn_is_projected_without_persisting_account(self):
        synthetic_account = "".join(str(digit) for digit in range(1, 10)) + "012"
        arn = f"arn:aws:sts::{synthetic_account}:assumed-role/voclabs/synthetic-session"
        projected = iam_role_arn_from_sts(arn)
        self.assertEqual(projected, f"arn:aws:iam::{synthetic_account}:role/voclabs")
        self.assertIsNone(iam_role_arn_from_sts("arn:aws:sts::not-an-account:assumed-role/voclabs/session"))

    def test_policy_summaries_redact_resource_names_and_account_scope(self):
        synthetic_account = "".join(str(digit) for digit in range(1, 10)) + "012"
        summary = resource_scope(f"arn:aws:iam::{synthetic_account}:role/synthetic-role")
        encoded = json.dumps(summary)
        self.assertEqual(summary["kind"], "iam-role")
        self.assertEqual(summary["account_scope"], "account-scoped")
        self.assertNotIn(synthetic_account, encoded)
        self.assertNotIn("synthetic-role", encoded)

    def test_custom_managed_policy_names_are_redacted(self):
        self.assertEqual(
            safe_policy_name("account-specific-random-policy", "arn:aws:iam::account:policy/custom", 2),
            "customer-managed-policy-2",
        )
        self.assertEqual(
            safe_policy_name("AmazonS3ReadOnlyAccess", "arn:aws:iam::aws:policy/AmazonS3ReadOnlyAccess", 1),
            "AmazonS3ReadOnlyAccess",
        )

    def test_simulation_evidence_projects_arn_to_scope_summary(self):
        class FakeAWS:
            def call(self, args, *, dry=False, timeout=15):
                return [{"Decision": "implicitDeny", "MissingContext": [], "EvalDecisionDetails": {}}]

        audit = IAMPhase02(FakeAWS())
        arn = "arn:aws:ec2:us-east-1:synthetic-account:instance/synthetic-instance"
        audit.simulate("test principal", "arn:aws:iam::synthetic-account:role/LabRole", "ec2:AssociateIamInstanceProfile", arn)
        encoded = json.dumps(audit.result["simulations"])
        self.assertNotIn("synthetic-account", encoded)
        self.assertNotIn("synthetic-instance", encoded)
        self.assertEqual(audit.result["simulations"][0]["resource_scope_summary"]["kind"], "ec2-instance")


class IAMPhase02GuardTests(unittest.TestCase):
    def test_unallowlisted_write_is_blocked_before_aws(self):
        class NeverCall:
            def call(self, *args, **kwargs):
                raise AssertionError("AWS must not be called")

        audit = IAMPhase02(NeverCall())
        with self.assertRaises(ValueError):
            audit.call(["ec2", "start-instances", "--instance-ids", "synthetic"])

    def test_association_is_blocked_for_broad_role_without_exception(self):
        class NeverCall:
            def call(self, *args, **kwargs):
                raise AssertionError("AWS mutation must not be called")

        audit = IAMPhase02(NeverCall())
        audit.role_is_broad = True
        audit.policy_review_complete = True
        audit.result["target"] = {
            "state": "stopped",
            "current_profile_name": None,
            "association_states": [],
            "association_profile_names": [],
            "vpc_match": True,
            "public_subnet_match": True,
            "root_volume_matches_private_journal": True,
            "metadata_tokens_required": True,
            "metadata_endpoint_enabled": True,
            "inbound": {"ssh_only_single_ipv4_32": True},
        }
        audit.result["profile_review"] = {"contains_expected_role": True}
        audit.result["role_review"] = {"trust_includes_ec2": True}
        audit.associate_if_permitted()
        self.assertEqual(audit.result["association"]["status"], "BLOCKED")
        self.assertEqual(audit.result["association"]["reason"], "preexisting-role-is-broader-than-runtime-design")

    def test_incomplete_policy_review_blocks_association_even_if_role_scope_looks_narrow(self):
        class NeverCall:
            def call(self, *args, **kwargs):
                raise AssertionError("AWS mutation must not be called")

        audit = IAMPhase02(NeverCall())
        audit.role_is_broad = False
        audit.policy_review_complete = False
        audit.role_simulation_gate_pass = True
        audit.result["target"] = {
            "state": "stopped",
            "current_profile_name": None,
            "association_states": [],
            "association_profile_names": [],
            "vpc_match": True,
            "public_subnet_match": True,
            "root_volume_matches_private_journal": True,
            "metadata_tokens_required": True,
            "metadata_endpoint_enabled": True,
            "inbound": {"ssh_only_single_ipv4_32": True},
        }
        audit.result["profile_review"] = {"contains_expected_role": True}
        audit.result["role_review"] = {"trust_includes_ec2": True}
        audit.associate_if_permitted()
        self.assertEqual(audit.result["association"]["status"], "BLOCKED")
        self.assertEqual(audit.result["association"]["reason"], "role-policy-review-incomplete")


if __name__ == "__main__":
    unittest.main()
