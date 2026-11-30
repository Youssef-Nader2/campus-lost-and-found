import json
import unittest

from preflight import (
    bucket_name_from_arn,
    instance_summary,
    ingress_summary,
    readonly_command,
    safe_code,
    select_owned_instance,
    volume_summary,
)


class PreflightHelpersTests(unittest.TestCase):
    def test_selects_only_journal_instance_with_expected_project_tags(self):
        row = {
            "InstanceId": "synthetic-instance",
            "Tags": [
                {"Key": "Project", "Value": "CampusLostAndFound"},
                {"Key": "ManagedBy", "Value": "Member2"},
                {"Key": "Phase", "Value": "03"},
                {"Key": "RunId", "Value": "private-run-marker"},
            ],
        }
        self.assertEqual(
            select_owned_instance([row], instance_id=row["InstanceId"], run_id="private-run-marker"),
            row,
        )
        self.assertIsNone(
            select_owned_instance([row], instance_id=row["InstanceId"], run_id="other-run")
        )
        self.assertIsNone(
            select_owned_instance([row, row], instance_id=row["InstanceId"], run_id="private-run-marker")
        )

    def test_instance_summary_omits_resource_and_account_identifiers(self):
        row = {
            "InstanceId": "synthetic-instance",
            "State": {"Name": "stopped"},
            "InstanceType": "t3.small",
            "Placement": {"AvailabilityZone": "us-east-1a"},
            "VpcId": "synthetic-vpc",
            "SubnetId": "synthetic-subnet",
            "IamInstanceProfile": {"Arn": "arn:aws:iam::account-id:instance-profile/LabInstanceProfile"},
            "RootDeviceName": "/dev/xvda",
            "BlockDeviceMappings": [
                {"DeviceName": "/dev/xvda", "Ebs": {"VolumeId": "synthetic-volume", "DeleteOnTermination": True}}
            ],
            "SecurityGroups": [{"GroupId": "synthetic-security-group"}],
        }
        summary = instance_summary(row, {"vpc": row["VpcId"], "public": row["SubnetId"]})
        encoded = json.dumps(summary)
        for private_value in (row["InstanceId"], row["VpcId"], row["SubnetId"], row["IamInstanceProfile"]["Arn"], "synthetic-volume", "synthetic-security-group", "account-id"):
            self.assertNotIn(private_value, encoded)
        self.assertEqual(summary["state"], "stopped")
        self.assertTrue(summary["matches_project_vpc"])
        self.assertEqual(summary["root_mapping_count"], 1)

    def test_volume_summary_omits_volume_and_instance_identifiers(self):
        source = [{
            "VolumeId": "synthetic-volume",
            "State": "in-use",
            "Size": 8,
            "VolumeType": "gp3",
            "Encrypted": True,
            "AvailabilityZone": "us-east-1a",
            "Attachments": [{"InstanceId": "synthetic-instance", "State": "attached"}],
        }]
        summary = volume_summary(source)
        self.assertEqual(summary[0]["size_gib"], 8)
        self.assertTrue(summary[0]["encrypted"])
        self.assertNotIn("synthetic-volume", json.dumps(summary))
        self.assertNotIn("synthetic-instance", json.dumps(summary))

    def test_aws_calls_are_read_only_allowlisted(self):
        self.assertTrue(readonly_command(["ec2", "describe-instances"]))
        self.assertTrue(readonly_command(["ec2", "describe-vpc-attribute"]))
        self.assertTrue(readonly_command(["ec2", "describe-volumes"]))
        self.assertTrue(readonly_command(["iam", "get-role"]))
        self.assertTrue(readonly_command(["iam", "list-role-policies"]))
        self.assertTrue(readonly_command(["iam", "simulate-principal-policy"]))
        self.assertTrue(readonly_command(["resourcegroupstaggingapi", "get-resources"]))
        self.assertFalse(readonly_command(["ec2", "start-instances"]))
        self.assertFalse(readonly_command(["ec2", "authorize-security-group-ingress"]))
        self.assertFalse(readonly_command(["s3api", "put-object"]))

    def test_ingress_projection_checks_ssh_scope_without_persisting_cidr(self):
        source = [{
            "IpProtocol": "tcp",
            "FromPort": 22,
            "ToPort": 22,
            "IpRanges": [{"CidrIp": "203.0.113.7/32"}],
        }]
        summary = ingress_summary(source)
        encoded = json.dumps(summary)
        self.assertTrue(summary["ssh_only_single_ipv4_32"])
        self.assertNotIn("203.0.113.7", encoded)
        self.assertEqual(summary["rules"][0]["ipv4_prefix_lengths"], [32])
        source[0]["IpRanges"][0]["CidrIp"] = "0.0.0.0/0"
        self.assertFalse(ingress_summary(source)["ssh_only_single_ipv4_32"])

    def test_error_codes_are_sanitized_and_bucket_arn_is_projected(self):
        self.assertEqual(safe_code("ExpiredToken"), "ExpiredToken")
        self.assertEqual(safe_code("private details removed"), "UnclassifiedError")
        self.assertEqual(bucket_name_from_arn("arn:aws:s3:::campus-lf-photos"), "campus-lf-photos")
        self.assertIsNone(bucket_name_from_arn("arn:aws:s3:::campus-lf-photos/reports/object"))


if __name__ == "__main__":
    unittest.main()
