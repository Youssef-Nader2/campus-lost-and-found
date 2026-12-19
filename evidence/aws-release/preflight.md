# AWS release preflight evidence

## Commands and results

```powershell
git fetch origin --quiet
git log -1 origin/main --format='%H %s'
git merge-base --is-ancestor 1ffb4a2b4a13fdf87bf84f1937f1cb4354536b87 origin/main
git merge-base --is-ancestor 72a371c3220e7bacfdc9aca03954f7ebbc84bc1b origin/main
.\scripts\check-aws.ps1
.\scripts\start-aws.ps1 -WhatIf
```

Both ancestry checks exited 0. The read-only check passed under role `voclabs`, with one EC2 instance, two EBS volumes and one bucket visible. Exact project EC2, encrypted data volume, encrypted snapshot and S3 controls matched. The S3 bucket had versioning enabled and all four public-access blocks enabled.

The guarded dry run exited 1 and reported: “A prior private AWS run record exists. Run stop-aws.ps1 and verify cleanup before starting again. No AWS writes were issued.”

Independent read-only `ec2 describe-instances` and `ec2 describe-security-group-rules` checks used the project selectors from the private manifest. They showed a running instance, one saved SSH baseline rule and exactly two rules recorded by the earlier run (TCP/22 and TCP/8080). Neither temporary rule nor the baseline rule matched the workstation's current source. The trusted host-key alias exists locally. The saved run's address differs from the current instance address. No raw address or private identifiers are retained here.

```powershell
python -m pytest -q -p no:cacheprovider infra/member-4/test_deploy_consistency.py infra/member-4/test_start_aws_compose.py infra/member-4/test_start_aws_admin.py tests/unit/test_photo_urls.py tests/unit/test_image_boundaries_phase06.py
docker build --platform linux/amd64 --target runtime --label org.opencontainers.image.revision=72a371c3220e7bacfdc9aca03954f7ebbc84bc1b -t campus-lost-and-found-api:aws-release-72a371c .
```

Pytest reported `30 passed in 3.47s`. The Docker build reused cached layers. Docker inspection verified the revision label and `linux/amd64`. The image stayed local.
