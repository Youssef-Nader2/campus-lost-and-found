# Canvas text entry

**CSE363 Cloud Computing · Milestone C · Campus Lost & Found**

Campus Lost & Found is a containerized campus reporting application. It supports creating a lost or found report with a photo, searching and reopening it, and marking it returned through a protected admin workflow. Our AWS rehearsal used EC2, Docker Compose, PostgreSQL on encrypted EBS, and a private, versioned S3 bucket.

In the December 19 live rehearsal, HTTP health returned 200 from the approved operator source, direct DB/admin connections timed out, and the app container's LabRole made one allowed S3 request and received one genuine IAM authorization denial. A controlled app stop produced HTTP 502. Guarded recreation restored HTTP 200, preserved the original PostgreSQL cluster and seven preexisting records, and returned the resolved synthetic report with its unchanged photo. The separate historical snapshot restore verified a sample file. The rehearsal closed the tunnel, stopped EC2 and restored the saved SSH-only ingress.

See the accompanying **Campus Lost & Found — Milestone C Final Technical Report** for the architecture, verification results, cost assumptions, scope of recovery, contribution evidence, references and AI assistance disclosure. Individual understanding and contributions are assessed in the discussion. [Milestone C repository package](https://github.com/Youssef-Nader2/campus-lost-and-found/tree/codex/milestone-c-phase-01/docs/milestone-c)
