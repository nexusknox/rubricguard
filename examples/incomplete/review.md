# RubricGuard review: `password-reset-v1` (task `password-reset`)

**Review status: CHANGES REQUIRED**

_Approved means no critical or error finding is confirmed or awaiting a decision. Warnings and info findings never block approval but are listed for the record._

| # | Severity | Rule | Where | Decision | Reviewer | Rationale | Fingerprint |
|---|---|---|---|---|---|---|---|
| 1 | error | RG-ALN-001 | requirement:R2 | confirmed | reviewer-a | Expired tokens must be rejected; add a criterion with a frozen clock. | `9610fd563b73c6cf` |
| 2 | error | RG-ALN-001 | requirement:R3 | confirmed | reviewer-a |  | `45d69994509bf0a7` |
| 3 | warning | RG-ALN-005 | task.description | accepted_risk | reviewer-b | Hashed storage is checked in the separate security review, not this rubric. | `798223a970e81eb3` |
| 4 | warning | RG-FPR-004 | prohibited:1 | **unreviewed** | - | - | `0b5d9f30a22684b9` |
| 5 | warning | RG-VER-004 | criterion:C1 | dismissed | reviewer-b | Graders inspect the captured outbox; receiving the email is observable. | `d5c0431057c31fd5` |
