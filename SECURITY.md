# Security reporting

For suspected vulnerabilities, including native crashes, memory corruption or
input that bypasses configured limits, email the maintainer at
[tom.kearvell@gmail.com](mailto:tom.kearvell@gmail.com). Please avoid public issues
containing exploit details until the maintainer has assessed the report.

Include the smallest reproducer you can share, cjson5/Python versions, OS,
architecture and any sanitizer output. Do not send credentials or private data.
There is no guaranteed response time or bug bounty.

Until the first stable release, fixes target the current release candidate.
After `0.1.0`, fixes target the latest `0.1.x` release; older prereleases do not
receive separate backports. Broader maintenance commitments require a new policy.

Applications should choose document depth/size/integer limits for their inputs.
The [API](docs/api.md#limits-and-errors) and
[performance record](docs/performance.md#targets-and-input-profiles) explain the
units and limitations. A size cap is not a total memory or execution-time budget.
