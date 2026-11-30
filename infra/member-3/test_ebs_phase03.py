"""Synthetic safety tests for Member 3's EBS device and mount helpers."""

import unittest

from ebs_phase03 import (
    DATA_FILESYSTEM,
    DATA_MOUNTPOINT,
    SafetyError,
    ensure_fstab_entry,
    fstab_entry,
    mount_guard_result,
    normalize_ebs_volume_id,
    select_blank_data_device,
)


TARGET_VOLUME = "vol-0abc1234def567890"
ROOT_VOLUME = "vol-0fed9876abc543210"
FILESYSTEM_UUID = "12345678-1234-4abc-8def-1234567890ab"


def blank_disk(path="/dev/nvme1n1", serial="vol0abc1234def567890", **overrides):
    row = {
        "path": path,
        "name": path.rsplit("/", 1)[-1],
        "type": "disk",
        "pkname": None,
        "serial": serial,
        "size": 8 * 1024**3,
        "ro": False,
        "uuid": None,
        "fstype": None,
        "label": None,
        "partuuid": None,
        "pttype": None,
        "parttype": None,
        "mountpoints": [],
        "children": [],
    }
    row.update(overrides)
    return row


def inventory(candidate=None, *, root_serial="vol0fed9876abc543210"):
    candidate = candidate or blank_disk()
    return {
        "blockdevices": [
            {
                "path": "/dev/nvme0n1",
                "name": "nvme0n1",
                "type": "disk",
                "serial": root_serial,
                "size": 8 * 1024**3,
                "ro": False,
                "uuid": None,
                "fstype": None,
                "mountpoints": [],
                "children": [
                    {
                        "path": "/dev/nvme0n1p1",
                        "name": "nvme0n1p1",
                        "pkname": "nvme0n1",
                        "type": "part",
                        "serial": None,
                        "size": 8 * 1024**3,
                        "ro": False,
                        "uuid": "root-filesystem-uuid",
                        "fstype": "xfs",
                        "mountpoints": ["/"],
                        "children": [],
                    }
                ],
            },
            candidate,
        ]
    }


def select(tree=None, **kwargs):
    return select_blank_data_device(
        tree or inventory(),
        expected_volume_id=kwargs.pop("expected_volume_id", TARGET_VOLUME),
        root_source=kwargs.pop("root_source", "/dev/nvme0n1p1"),
        mounted_sources=kwargs.pop("mounted_sources", ["/dev/nvme0n1p1"]),
        wipefs_signatures=kwargs.pop("wipefs_signatures", {"/dev/nvme1n1": []}),
        holders=kwargs.pop("holders", {"/dev/nvme1n1": []}),
        **kwargs,
    )


class EBSDeviceSafetyTests(unittest.TestCase):
    def test_normalizes_ec2_volume_id_and_nvme_serial(self):
        self.assertEqual(normalize_ebs_volume_id(TARGET_VOLUME), "vol0abc1234def567890")
        self.assertEqual(normalize_ebs_volume_id("vol0abc1234def567890"), "vol0abc1234def567890")
        self.assertIsNone(normalize_ebs_volume_id("not-a-volume"))

    def test_selects_only_exact_blank_target_disk(self):
        self.assertEqual(select(), "/dev/nvme1n1")

    def test_refuses_the_root_disk_even_when_its_serial_matches(self):
        tree = inventory(root_serial="vol0abc1234def567890")
        tree["blockdevices"] = tree["blockdevices"][:1]
        with self.assertRaisesRegex(SafetyError, "ROOT_DEVICE_EXCLUDED"):
            select(
                tree,
                wipefs_signatures={"/dev/nvme0n1": []},
                holders={"/dev/nvme0n1": []},
            )

    def test_refuses_duplicate_volume_serial_matches(self):
        second = blank_disk(path="/dev/nvme2n1")
        with self.assertRaisesRegex(SafetyError, "EXPECTED_VOLUME_DEVICE_NOT_UNIQUE"):
            select(inventory() | {"blockdevices": inventory()["blockdevices"] + [second]})

    def test_refuses_existing_filesystem_signature(self):
        with self.assertRaisesRegex(SafetyError, "TARGET_HAS_EXISTING_SIGNATURE"):
            select(wipefs_signatures={"/dev/nvme1n1": ["xfs"]})

    def test_refuses_lvm_raid_or_partition_children(self):
        with self.assertRaisesRegex(SafetyError, "TARGET_HAS_CHILD_DEVICES"):
            select(inventory(blank_disk(children=[{"path": "/dev/nvme1n1p1"}])))
        with self.assertRaisesRegex(SafetyError, "TARGET_NOT_WHOLE_DISK"):
            select(inventory(blank_disk(type="lvm")))

    def test_refuses_mounted_target(self):
        with self.assertRaisesRegex(SafetyError, "TARGET_IS_MOUNTED"):
            select(mounted_sources=["/dev/nvme0n1p1", "/dev/nvme1n1"])

    def test_refuses_device_holders(self):
        with self.assertRaisesRegex(SafetyError, "TARGET_HAS_HOLDERS"):
            select(holders={"/dev/nvme1n1": ["dm-0"]})

    def test_refuses_wrong_size_and_read_only_disk(self):
        with self.assertRaisesRegex(SafetyError, "TARGET_SIZE_MISMATCH"):
            select(inventory(blank_disk(size=4 * 1024**3)))
        with self.assertRaisesRegex(SafetyError, "TARGET_READ_ONLY_OR_UNKNOWN"):
            select(inventory(blank_disk(ro=True)))

    def test_refuses_missing_signature_or_holder_inventory(self):
        with self.assertRaisesRegex(SafetyError, "WIPEFS_INVENTORY_INCOMPLETE"):
            select(wipefs_signatures={})
        with self.assertRaisesRegex(SafetyError, "HOLDER_INVENTORY_INCOMPLETE"):
            select(holders={})


class FstabSafetyTests(unittest.TestCase):
    def test_entry_is_idempotent(self):
        initial = "# managed filesystems\n"
        once, added = ensure_fstab_entry(initial, FILESYSTEM_UUID)
        twice, added_again = ensure_fstab_entry(once, FILESYSTEM_UUID)
        self.assertTrue(added)
        self.assertFalse(added_again)
        self.assertEqual(once, twice)
        self.assertEqual(once.count(DATA_MOUNTPOINT), 1)
        self.assertEqual(fstab_entry(FILESYSTEM_UUID).split()[2], DATA_FILESYSTEM)

    def test_rejects_mountpoint_or_uuid_conflicts_without_rewriting(self):
        with self.assertRaisesRegex(SafetyError, "FSTAB_ENTRY_CONFLICT"):
            ensure_fstab_entry(
                f"UUID=aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa {DATA_MOUNTPOINT} xfs defaults 0 2\n",
                FILESYSTEM_UUID,
            )
        with self.assertRaisesRegex(SafetyError, "FSTAB_ENTRY_CONFLICT"):
            ensure_fstab_entry(
                f"UUID={FILESYSTEM_UUID} /mnt/other xfs defaults 0 2\n",
                FILESYSTEM_UUID,
            )

    def test_rejects_malformed_active_fstab_row(self):
        with self.assertRaisesRegex(SafetyError, "FSTAB_ACTIVE_ENTRY_MALFORMED"):
            ensure_fstab_entry("/dev/unknown /mnt/data\n", FILESYSTEM_UUID)


class MountGuardTests(unittest.TestCase):
    def test_accepts_only_expected_mounted_uuid_and_filesystem(self):
        result = mount_guard_result(
            expected_uuid=FILESYSTEM_UUID,
            expected_mountpoint=DATA_MOUNTPOINT,
            actual_target=DATA_MOUNTPOINT,
            actual_uuid=FILESYSTEM_UUID,
            actual_fstype=DATA_FILESYSTEM,
            directory_exists=True,
            is_mountpoint=True,
        )
        self.assertEqual(result, {"status": "PASS", "reason": "expected_data_mount_verified"})

    def test_fails_closed_when_directory_exists_but_mount_is_absent(self):
        result = mount_guard_result(
            expected_uuid=FILESYSTEM_UUID,
            expected_mountpoint=DATA_MOUNTPOINT,
            actual_target="/",
            actual_uuid="root-filesystem-uuid",
            actual_fstype="xfs",
            directory_exists=True,
            is_mountpoint=False,
        )
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["reason"], "expected_mount_not_active")

    def test_fails_closed_for_wrong_uuid_filesystem_target_or_missing_directory(self):
        base = {
            "expected_uuid": FILESYSTEM_UUID,
            "expected_mountpoint": DATA_MOUNTPOINT,
            "actual_target": DATA_MOUNTPOINT,
            "actual_uuid": FILESYSTEM_UUID,
            "actual_fstype": DATA_FILESYSTEM,
            "directory_exists": True,
            "is_mountpoint": True,
        }
        cases = [
            ("mounted_volume_uuid_mismatch", {"actual_uuid": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"}),
            ("filesystem_type_mismatch", {"actual_fstype": "ext4"}),
            ("expected_mount_not_active", {"actual_target": "/srv/other"}),
            ("mount_directory_missing", {"directory_exists": False}),
            ("expected_uuid_invalid", {"expected_uuid": "unknown"}),
        ]
        for expected_reason, change in cases:
            with self.subTest(reason=expected_reason):
                result = mount_guard_result(**(base | change))
                self.assertEqual(result, {"status": "BLOCKED", "reason": expected_reason})

    def test_mount_guard_recovers_after_expected_mount_is_restored(self):
        result = mount_guard_result(
            expected_uuid=FILESYSTEM_UUID,
            expected_mountpoint=DATA_MOUNTPOINT,
            actual_target=DATA_MOUNTPOINT,
            actual_uuid="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            actual_fstype=DATA_FILESYSTEM,
            directory_exists=True,
            is_mountpoint=True,
        )
        self.assertEqual(result["status"], "BLOCKED")
        recovered = mount_guard_result(
            expected_uuid=FILESYSTEM_UUID,
            expected_mountpoint=DATA_MOUNTPOINT,
            actual_target=DATA_MOUNTPOINT,
            actual_uuid=FILESYSTEM_UUID,
            actual_fstype=DATA_FILESYSTEM,
            directory_exists=True,
            is_mountpoint=True,
        )
        self.assertEqual(recovered["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
