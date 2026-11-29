# Phase 03 trusted SSH and bootstrap status

**PARTIAL / BLOCKED:** the existing project instance remains stopped. The private key ACL, unique match to the existing lab key pair, and current approved SSH `/32` were rechecked locally without recording any key material or address. The exact instance, Phase 02 subnet, project security group, ownership tags and encrypted root volume were rechecked through the `campus-lab` profile in `us-east-1`. The saved user data exactly matches the local bootstrap script, but this proves only configuration, not execution.

## Console output investigation

The local AWS CLI is 2.42.5. Its `get-console-output --help` confirms both `--latest` and `--no-latest`; help required adding the already-installed Git for Windows `usr/bin` to the child process PATH because Windows otherwise reported that `cat` was unavailable. The [AWS CLI reference](https://docs.aws.amazon.com/cli/latest/reference/ec2/get-console-output.html) documents both flags and states that CLI tools decode the API's base64 console output. Accordingly, the runtime uses `--output json` and JSON parsing only; it does not base64-decode an already-decoded console string.

Fresh cached and `--latest` reads were both successful. Each JSON result held 10,775 characters, contained a cloud-init `finished` marker, and contained no `BEGIN SSH HOST KEY FINGERPRINTS`, host public-key block, or SHA256 fingerprint. The JSON and text output variants had equal non-empty line content; Windows text rendering added 104 blank lines from carriage-return formatting. Runtime continues to use JSON. Raw logs and fingerprints were not saved. The earlier first console request's unclassified exit 255 remains recorded in the original recovery report.

The [AWS fingerprint procedure](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connection-prereqs-general.html) locates fingerprints inside the SSH host-key fingerprint block. The AWS Console's separate **Actions > Monitor and troubleshoot > Get system log** view was not opened in this run, so no alternate Console-only log segment was examined.

## Out-of-band options

A read-only check found no SSM managed-node record and no instance profile. EC2 Serial Console access is enabled at account level, and IAM policy simulation returned `allowed` for `ec2-instance-connect:SendSerialConsoleSSHPublicKey`; neither result is a live connection. The [AWS Serial Console guide](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configure-access-to-serial-console.html) says Linux boot logs can be monitored without an OS password, while logging in for troubleshooting requires a password-based user. The instance is stopped, and the [connection prerequisites](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-serial-console-prerequisites.html) require it to be running. The serial console is therefore a viable candidate for obtaining a trusted boot-log fingerprint during a bounded restart, but no serial session was attempted.

This brief requires a fresh dashboard balance and session time plus explicit approval for any such restart under the cumulative USD 1 Phase 03 cap. Those values and that specific approval were not supplied in this run. No restart, serial session, key scan, SSH authentication, user-data change, IAM change, or AWS resource write was performed.

Until the fingerprint is retrieved from an authorized trusted path and matched to the host key, **do not authenticate over SSH**. After that gate, the existing validator uses an isolated known-hosts file, exact key type and fingerprint matching, and `StrictHostKeyChecking=yes`. The required OS, cloud-init, filesystem and Docker service/version checks have not been run. No Docker or application result is claimed.
