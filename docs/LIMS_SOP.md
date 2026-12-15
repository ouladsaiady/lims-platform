# LIMS Platform Standard Operating Procedures

**Document status:** implementation-aligned training SOPs for the current
development application. These documents do not validate diagnostic methods,
reference intervals, QC acceptance limits, clinical decisions, or regulatory
reporting. The laboratory must approve its own controlled procedures before
using real work.

## SOP 1 — Laboratory setup

### Purpose
Create a laboratory tenant and prepare its initial operational configuration.

### Scope
Platform-level laboratory creation and laboratory-level catalogs/QC setup.
General lab profile fields such as address and contact information are not
available in the current UI.

### Responsibilities
- **Super Admin:** create the laboratory and its first Admin.
- **Laboratory Admin:** configure employees, sample types, tests, and QC.
- **Laboratory technical lead:** approve actual method definitions, limits,
  and control targets outside the software's demonstration defaults.

### Prerequisites
An active Super Admin account and approved laboratory name/type. For
configuration, an active laboratory Admin account.

### Procedure
1. Sign in as Super Admin and select **+ Create Laboratory**.
2. Enter **Laboratory Name**; choose **Clinical**, **Veterinary**, or
   **Environmental**; select **Create Laboratory**.
3. Select the new laboratory and choose **+ Add Laboratory Administrator**.
4. Enter **Username**, **Email**, and a password of at least 12 characters;
   select **Create Administrator**.
5. Sign out; sign in as the laboratory Admin.
6. Open **Test & Sample Catalogs** and add approved sample types and test
   definitions. For quantitative tests enter approved reference/critical
   thresholds; for qualitative tests enter allowed values and mappings.
7. Open **Results** → **QC requirements and records**; add each required
   control with target test or method, type, expected value, tolerance where
   relevant, and approved validity period.
8. Verify the laboratory type and configuration with the responsible
   laboratory lead.

### Acceptance criteria
The laboratory appears with the intended type; the Admin can sign in; active
sample types/tests appear in selection lists; QC policy targets the intended
test or method.

### Error handling
Resolve duplicate laboratory names, usernames, or email addresses. If a type
is incorrect, the current UI cannot edit it; contact the platform owner
instead of creating duplicate operational records.

### Records generated
Laboratory and Admin records; catalog and QC configuration records; applicable
audit entries.

## SOP 2 — Employee and permission management

### Purpose
Create staff accounts and assign least-privilege application roles.

### Scope
Laboratory employee creation and role changes in the React UI. Account
deactivation, reset, and deletion are not exposed in the UI.

### Responsibilities
Laboratory Admin requests/creates accounts and reviews role assignments.
Super Admin creates the first Admin. Each user protects their credentials.

### Prerequisites
An active laboratory Admin account and approved employee identity, email, and
role.

### Procedure
1. Sign in as Admin; open **Manage Employees**.
2. Choose **+ Add Employee**.
3. Enter **Username**, **Email**, **Password** (minimum 12 characters), and
   **Select Role**: Technician, Reviewer, Read Only, or Administrator.
4. Select **Create Employee** and verify the success message.
5. Choose **View Employees** to check username, current role, and active
   status.
6. To change an active employee's role, select the role under **Change Role**
   and select **Save**. Do not attempt to change your own role.
7. Confirm the employee's access matches their duties.

### Acceptance criteria
The employee appears in the laboratory employee list with the intended role.
Roles available in the UI are `admin`, `technician`, `reviewer`, and
`readonly`; Super Admin is not assignable here.

### Error handling
Resolve duplicate username/email errors. Passwords under 12 characters are
rejected. If a user is inactive, the UI does not allow role changes; contact
the platform owner for account administration.

### Records generated
User account and role-change audit event where applicable.

## SOP 3 — Sample accessioning

### Purpose
Record received material with a traceable sample identifier and parent record.

### Scope
The React accessioning workflow is implemented for veterinary registrations.
Clinical and environmental order/sample entry currently require API operations
and are outside this UI SOP.

### Responsibilities
Administrator or Technician verifies source information and records sample
type and context. Laboratory staff apply local receipt/labeling procedures.

### Prerequisites
Active farm, flock, and sample type for a veterinary registration. Relevant
test catalog entries if tests are already known.

### Procedure
1. Open **New Registration**.
2. Enter optional **Suspected Disease or Condition**, **Suspected Pathogen**,
   and **Investigation Notes**.
3. Choose required **Farm** and **Flock**. Create a missing farm/flock using
   **➕ Add Farm** or **+ Add Flock**, then select it.
4. Under **Samples**, choose **Sample Type** for every sample.
5. If tests are known, choose **+ Add Test** and select a catalog test for
   each row. If tests are not known, leave each sample's test list empty;
   tests can be assigned later under **Results**.
6. Use **+ Add Another Sample** for additional material; remove accidental
   rows with **Remove**.
7. Select **Register Samples**. Verify registration and generated sample IDs.
8. Select **Print Label** for one sample or **Print All Labels**; verify
   printed registration ID, sample ID, type, and barcode.

### Acceptance criteria
The registration and at least one sample are created; each sample has an
active type; veterinary samples reference the selected farm/flock; generated
sample IDs are unique; initial sample status is RECEIVED.

### Error handling
Correct missing farm/flock/type, inactive or unavailable catalog entries, or
duplicate manually supplied identifiers. Allow print pop-ups. Do not submit a
second time solely because a list refresh failed; verify whether the first
registration succeeded.

### Records generated
Registration, sample(s), any selected test(s), and associated creation audit
events. Printed labels are generated by the browser.

## SOP 4 — Test assignment

### Purpose
Associate the intended active catalog test with a sample.

### Scope
Assignment from registration or the **Results** page.

### Responsibilities
Administrator or Technician confirms sample identity and authorized test
request before assignment.

### Prerequisites
Existing sample and active test catalog entry. For unknown-at-accession tests,
complete accessioning first.

### Procedure
1. Open **Results** → **Assign a catalog test**.
2. Choose the sample in **Sample**.
3. Choose the requested **Catalog test**.
4. Select **Assign test**.
5. Verify the test under **Tests awaiting results** and confirm the sample
   number.

### Acceptance criteria
The test appears once under the intended sample and begins in ORDERED status.

### Error handling
If no catalog test appears, ask an Admin to activate/configure it. A duplicate
test assignment is rejected. Confirm the selected sample before retrying.

### Records generated
Test assignment and creation audit event. Assignment is not the same as
marking the test IN_PROGRESS or COMPLETED; the current UI has no test status
buttons.

## SOP 5 — Quality control

### Purpose
Configure and record test/method QC required by the release workflow.

### Scope
Laboratory QC configuration and per-test positive controls, negative controls,
blanks, or reference standards in the Results page.

### Responsibilities
- **Administrator:** configure and maintain QC policy.
- **Administrator or Technician:** record observed controls.
- **Laboratory technical lead:** approve expected values, tolerance, validity,
  and actual laboratory acceptance practices.

### Prerequisites
Active test catalog/method; assigned test for each control record; approved
QC specifications.

### Procedure
1. As Admin, open **Results** → **QC requirements and records**.
2. In **Configure a laboratory QC requirement**, choose **Test catalog** or
   enter **Method**. Select **Control type** and enter **Expected value**.
3. Enter **Numeric tolerance** if applicable; set **QC validity (hours)** to
   1–168 (default 24); leave **Required before result release** checked when
   required.
4. Select **Save QC requirement**. Confirm target, type, expected value,
   validity, and required/optional status in the list.
5. After a test is assigned, as Admin or Technician use **Record a control for
   a test**: choose **Test**, choose applicable **QC configuration**, enter
   **Observed value**, and select **Record QC**.
6. Review PASS/FAIL, operator, time, and freshness/expiry state. Record every
   required control type for every applicable test.
7. If policy changes, create a new policy when the target/control definition
   changes. If changing validity, use **Update validity**; repeat controls
   because the configuration version changes.

### Acceptance criteria
Each required control has a PASS record for the same test and current
configuration version, recorded after the test assignment and within validity.
No later failed record supersedes the needed pass.

### Error handling
Wrong target, inactive configuration, mismatch, missing record, failed value,
expired validity, or stale version blocks release. Correct the cause and create
a new valid record; do not alter or bypass the QC release gate. Required
policies cannot be deactivated or made optional in place.

### Records generated
QC configuration/version and QC record with expected-value snapshot,
tolerance/version snapshot, observed value, PASS/FAIL, operator, timestamp,
and audit event.

## SOP 6 — Result entry

### Purpose
Enter an accurate preliminary result linked to the assigned test.

### Scope
Quantitative and qualitative catalog-based results, plus legacy tests without
a catalog where the UI exposes manual unit/reference fields.

### Responsibilities
Administrator or Technician enters and verifies the result. The laboratory's
approved method governs measurement and interpretation.

### Prerequisites
Assigned test; applicable QC recorded as required by local procedure; approved
test catalog configuration.

### Procedure
1. Open **Results** → **Tests awaiting results**.
2. Verify sample and test details, then select **Enter result**.
3. For a qualitative catalog test, select an allowed **Qualitative result**.
   For quantitative, enter numeric **Result value**. Check displayed unit and
   reference guidance.
4. For a test without a catalog, enter **Result value** and, if applicable,
   **Unit** and **Reference range**.
5. Select **Save preliminary result**.
6. Verify the record in **Laboratory results**, including value, auto flag,
   interpretation, reference, and PRELIMINARY status.

### Acceptance criteria
One result is linked to the intended test, passes type/value validation, and
has PRELIMINARY status. Catalog-based interpretation and historical snapshots
match the configuration used at entry.

### Error handling
Correct invalid numeric/qualitative values or unit mismatches. If a result is
already present, use the defined review/correction lifecycle rather than
creating duplicate data through another route.

### Records generated
Result, interpretation/configuration snapshots, and CREATE audit event.

## SOP 7 — Result review and approval

### Purpose
Review submitted results and release only eligible approved results.

### Scope
PENDING_REVIEW → APPROVED/REJECTED → RELEASED workflow.

### Responsibilities
Administrator or Reviewer performs review and release. Administrator or
Technician submits results. Local policy should define reviewer independence;
the application does not enforce it.

### Prerequisites
Result in PENDING_REVIEW; reviewer/admin access; current required QC before
release.

### Procedure
1. Open **Results** → **Laboratory results** and locate a PENDING_REVIEW
   result.
2. Inspect sample, test, value, reference, flag, interpretation, and **History**.
3. Select **Approve** if acceptable, or **Reject** and enter a reason.
4. For an approved result, confirm required QC is current, then select
   **Release**.
5. Verify RELEASED status and recorded reviewer/releaser information.

### Acceptance criteria
Accepted results transition through APPROVED to RELEASED. Rejected results
retain a reason and require resubmission before further review. Release is
blocked unless prior approval and required current QC are satisfied.

### Error handling
Resolve missing/failed/stale/outdated QC before retrying. On a 409 conflict,
allow UI refresh and verify current status before another action. Never try to
force an invalid transition.

### Records generated
Status-change audit entries, reviewer/release identity and timestamps, and
rejection reason where applicable.

## SOP 8 — Result correction

### Purpose
Correct an approved but not yet released result with a reason and renewed
review.

### Scope
The current supported correction path is for APPROVED results only. RELEASED
and legacy FINAL records are locked.

### Responsibilities
Administrator or Reviewer authorizes/records the correction. A reviewer
subsequently re-reviews the corrected value under local policy.

### Prerequisites
Result status APPROVED; corrected value supported by the stored result type;
documented correction reason.

### Procedure
1. Locate the APPROVED result in **Results** → **Laboratory results**.
2. Select **Correct**.
3. Enter the corrected value in the prompt **Corrected result value**.
4. Enter the justification in **Reason for this post-approval correction**.
5. Verify the updated result returns to PENDING_REVIEW.
6. Re-run the normal review, approval, QC, and release process.

### Acceptance criteria
The correction reason and previous/new values are auditable; interpretation is
recalculated from the stored snapshots; status returns to PENDING_REVIEW.

### Error handling
A blank reason or invalid value is rejected. A RELEASED/FINAL result returns a
conflict and remains locked. Do not create a replacement result to bypass
that lock; contact the platform owner for an approved future correction path.

### Records generated
Updated result fields, correction reason, CORRECTION audit event, and later
review/release events.

## SOP 9 — Report release

### Purpose
Generate a final printable report only after the parent workflow is complete.

### Scope
Registration and order report output from the Results page. A report is a
browser print view, not a digitally signed or transmitted report.

### Responsibilities
Reviewer/Admin releases results; authorized laboratory user generates and
checks the report against local release policy.

### Prerequisites
At least one test assigned; latest result for every assigned test RELEASED;
all required QC currently passing, current-version, and unexpired.

### Procedure
1. Confirm all tests in the registration/order have a RELEASED latest result.
2. Resolve any QC blockers shown on the Results report card.
3. Open **Results** → **Registration reports**.
4. Verify the parent identifier and sample/test summary.
5. Select **Print report** and review the browser print preview.
6. Print or use the browser's save-to-PDF option according to local policy.
7. Verify identity, results, flags, interpretations, reviewer details, and
   final conclusion before external use.

### Acceptance criteria
The server accepts the report request only after all assigned tests are
released and required QC is current. The report displays released results
only.

### Error handling
If the button is disabled or request returns a conflict, inspect incomplete
tests and QC blockers; correct the underlying workflow and retry. If no print
window appears, allow pop-ups. Do not bypass server report checks.

### Records generated
Report data with generated timestamp and a browser print view. The current app
does not create an audit event for report viewing/printing or persist a signed
report artifact.

## SOP 10 — Diagnostic investigation

### Purpose
Maintain suspected conditions, notes, findings, and conclusions while tests
are assigned and results are reviewed.

### Scope
Registration- and order-associated investigation fields.

### Responsibilities
Administrator, Technician, or Reviewer updates investigation details; the
responsible laboratory professional approves conclusions under local policy.

### Prerequisites
Registration/order with at least one sample. Investigation update access.

### Procedure
1. Open **Results** → **Investigation details**.
2. Choose the correct **Registration or order**.
3. Enter **Suspected diseases or conditions (one per line)**, **Investigation
   notes**, **Preliminary findings**, and/or **Final conclusion**.
4. Select **Save investigation**.
5. Verify the saved values and use the final report after all test/release/QC
   gates are satisfied.
6. If the required tests were unknown at accessioning, assign them under
   **Assign a catalog test**.

### Acceptance criteria
The selected parent shows the intended investigation fields and an associated
investigation history/audit event. No test or conclusion is inferred by the
software.

### Error handling
If the parent is not listed, confirm it has a sample. If save fails, review the
message and permissions; do not assume changes were saved. API rejects invalid
field shapes or overlong text.

### Records generated
Updated registration/order investigation fields, InvestigationUpdate record,
and audit event.

## SOP 11 — Audit trail review

### Purpose
Inspect recorded laboratory changes and investigate a specific result's
history.

### Scope
Administrator full laboratory audit page and per-result history available to
laboratory roles.

### Responsibilities
Laboratory Admin reviews the lab-level trail; authorized staff inspect
result-specific history. Escalate unexplained activity under local policy.

### Prerequisites
Active account; Administrator role for **Audit History** page.

### Procedure
1. For the full trail, open **Audit History**.
2. Filter **Action** and/or **Employee**; use **Clear filters** to reset.
3. Review event, employee, action, record, and date/time.
4. Select **Details** to inspect **Previous values** and **New values**.
5. Use **Previous**/**Next** to review additional pages.
6. For one result, open **Results** → **Laboratory results** → **History**.
7. Record the event ID, affected record, actor, timestamps, and relevant
   values in the organization's investigation record if escalation is needed.

### Acceptance criteria
The reviewer can identify the event, actor where known, affected record, and
captured before/after values. No matching events is not proof that no activity
occurred; only instrumented events appear.

### Error handling
If the audit page is unavailable, confirm Administrator access and laboratory
status. If events appear incomplete, preserve the available identifiers and
contact the platform owner; the current UI has no export or audit repair tool.

### Records generated
No new LIMS record is generated by viewing the audit trail. The application
returns existing audit events; any investigation note is maintained under
local policy.
