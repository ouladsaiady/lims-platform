# LIMS Platform User Manual

**Audience:** laboratory administrators and staff using the current React
interface. This manual describes the implementation currently in the
repository; it is not a validated clinical or veterinary procedure.

## 1. Introduction

LIMS Platform is a multi-laboratory application for laboratory setup, patients
and orders, veterinary registrations, samples, test assignments, results,
quality control (QC), investigations, review, release, and printable reports.
Laboratory records are scoped to the signed-in user's laboratory. A platform
Super Admin works at the platform level and does not use a laboratory
workspace.

The common data flow is:

```text
Clinical API workflow: Patient → Order → Sample → Test → Result
Veterinary UI workflow: Farm → Flock → Registration → Sample → Test → Result
                                                                  ↓
                                                QC → Review → Approval → Release
                                                                  ↓
                                                        Printable report
```

Result release and report generation are separate steps. Each required result
must pass review and release checks; the report endpoint also checks that
required QC remains current.

> **Use limitation:** The project is under active development and is not
> validated or approved for real patient care, diagnostic interpretation, or
> regulatory reporting. Use only under your organization's approved validation
> and governance processes. Catalog limits, reference intervals, critical
> thresholds, QC targets, and example values must be established and approved
> by qualified laboratory personnel.

## 2. Sign in, sign out, and navigation

### Sign in

1. Open the deployed LIMS web application.
2. On the **LIMS Platform** sign-in page, enter **Username** and **Password**.
3. Select **Sign In**.
4. On success, the application opens the user's platform or laboratory
   workspace. On failure it displays an error such as **Invalid username or
   password**.

Accounts are created by a platform Super Admin or laboratory Admin. The
application does not provide self-service registration or password reset in
the current React interface.

### Laboratory workspace navigation

The sidebar uses the laboratory type:

| Laboratory type | Operations shown |
|---|---|
| Clinical | **Dashboard**, **Patients**, **Orders**, **Samples**, **Results** |
| Veterinary | **Dashboard**, **New Registration**, **Farms**, **Flocks**, **Orders**, **Samples**, **Results** |
| Environmental | **Dashboard**, **Orders**, **Samples**, **Results** |

Laboratory Admins also see an **Administration** section with **Manage
Employees**, **Audit History**, and **Test & Sample Catalogs**. These options
are hidden from other laboratory roles in the React interface.

Select **Sign Out** in the workspace header to end the current UI session.
The platform administration screen uses **Logout**.

### Dashboard

**Path:** **Dashboard** in the sidebar.

The page displays total patient, order, and sample counts and the number of
**Released Results**. It also shows up to ten recent patients. The dashboard
does not provide create or edit controls.

**Roles:** all laboratory roles. A Super Admin is sent to the separate
platform administration screen instead.

## 3. Roles and permissions

The role is assigned to an account; laboratory records remain scoped to that
account's laboratory. The backend checks authorization even when a UI control
is hidden.

| Role | Current capabilities |
|---|---|
| **Super Admin** (`super_admin`) | Create and list laboratories and create a laboratory Admin for an active laboratory. Uses the platform screen, not a laboratory workspace. The UI displays laboratory active status but has no activate/deactivate control. |
| **Administrator** (`admin`) | Laboratory configuration; employee creation and role changes; catalog and QC configuration; operational create/update actions; result submission, review, rejection, approval, release, correction, and legacy re-review; audit review. |
| **Technician** (`technician`) | Operational work including veterinary farms/flocks and registrations, patient/order/sample/test/result creation where exposed, result submission, QC record entry, and investigation updates. Cannot configure catalogs or QC policy, review/approve/release results, or administer employees. |
| **Reviewer** (`reviewer`) | Read laboratory records, inspect QC and reports, edit investigation details, and review, reject, approve, release, correct an approved result, or submit a legacy `FINAL` result for re-review. Cannot enter results or record QC. |
| **Read Only** (`readonly`) | View operational records, QC information, reports, and per-result history. No changes. The separate Audit History administration page is not available in the UI to this role. |

The current system permits an Administrator to perform both operational entry
and review/release. It does **not** enforce independent review by a different
person. Organizations may choose to separate those duties in local procedures.

## 4. Platform Super Admin: laboratory management

**Path:** Sign in as `super_admin`; the **LIMS Platform Administration** screen
opens directly. There is no laboratory sidebar.

### Create a laboratory

1. Select **+ Create Laboratory**.
2. Enter **Laboratory Name**.
3. Choose **Laboratory Type**: **Clinical**, **Veterinary**, or
   **Environmental**.
4. Select **Create Laboratory**.

Both fields are required. The name must be unique. On success, the laboratory
appears in **Select Laboratory** and shows its type and active status.

### Create a laboratory Admin

1. Choose the target laboratory in **Select Laboratory**.
2. Select **+ Add Laboratory Administrator**.
3. Enter **Username**, **Email**, and **Password** (at least 12 characters).
4. Select **Create Administrator**.

Username and email must be unique. Passwords are not displayed again after
creation. The account is created as an active `admin` for the selected
laboratory.

**Roles:** Super Admin only. The current screen does not edit a laboratory's
name/type, activate or deactivate laboratories, or manage existing platform
admins.

## 5. Laboratory Admin configuration

The current UI does not have a general laboratory profile/settings form.
Laboratory name and type are set by the Super Admin. A laboratory Admin
configures staff, catalogs, and QC as described below.

### Employee management

**Path:** Laboratory workspace → **Manage Employees**.

To create an employee:

1. Select **+ Add Employee**.
2. Enter **Username**, **Email**, and **Password** (at least 12 characters).
3. Choose **Technician**, **Reviewer**, **Read Only**, or
   **Administrator** from **Select Role**.
4. Select **Create Employee**.

To inspect staff, select **View Employees**. For an active employee other than
yourself, choose a role in **Change Role** and select **Save**. The table shows
username, role, and active status. An Admin cannot change their own role or
change the role of an inactive employee. The UI does not offer account
deactivation, password reset, or account deletion.

**Roles:** Administrator only. Usernames and email addresses are unique across
the platform.

### Test and sample catalogs

**Path:** Laboratory workspace → **Test & Sample Catalogs**.

#### Add or edit a test

Complete the test form and select **Add test**. Required fields:

- **Test code**
- **Test name**
- **Result type**: **Qualitative** or **Quantitative**
- For a qualitative test, **Allowed result values** (one per line or
  comma-separated)

Optional fields include **Category**, **Testing method**, and **Unit**.

For qualitative tests, **Qualitative interpretations** accepts one mapping per
line in `value=interpretation` form. Allowed interpretations are **Positive**,
**Negative**, **Detected**, **Not Detected**, and **Inconclusive**. Only map
values included in the test's allowed result values.

For quantitative tests, configure **Reference minimum**, **Reference
maximum**, **Critical minimum**, and **Critical maximum** as applicable.
Ranges may be one-sided. The lower value must not exceed the upper value.
These settings are not substitutes for approved laboratory procedures.

Select **Save test changes** when editing, or **Cancel** to discard the edit.
Existing catalog rows provide **Edit** and **Activate**/**Deactivate**.
Deactivation removes an entry from active selection; it does not remove prior
assignments or results.

#### Add or edit a sample type

Under **Sample types**, enter **Sample type name** and select **Add sample
type**. Existing entries have **Edit** and **Activate**/**Deactivate**.

**Roles:** Administrator only. Catalog reads are available to laboratory
roles. Test code is unique within the laboratory.

### Quality control configuration

**Path:** Laboratory workspace → **Results** → **QC requirements and records**.
The configuration form is visible only to Administrators.

Complete:

- **Test catalog** (optional when **Method** is specified), or **Method**.
- **Control type**: **Positive control**, **Negative control**, **Blank**, or
  **Reference standard**.
- **Expected value** (required).
- **Numeric tolerance** (optional; non-negative).
- **QC validity (hours)**: whole number from 1 to 168; default 24.
- **Required before result release** (checked by default).

Select **Save QC requirement**. A target test or method is required. Existing
requirements show target, expected value, validity, whether required/optional,
active status, and configuration version. Admins can update **Validity
(hours)** with **Update validity**. Updating a configuration increments its
version; old passes no longer satisfy it. Optional requirements can be
**Deactivate**/**Activate**. A required policy cannot be made inactive or
optional in place.

**Roles:** Administrator configures; all laboratory roles can view.

## 6. Clinical patients and orders

### Register a patient

**Path:** Clinical laboratory → **Patients** → **Register Patient**.

Enter all required fields:

- **First name**
- **Last name**
- **Date of birth**
- **Medical record number**

Select **Register Patient**. The new patient is associated with the signed-in
laboratory and appears in **All Patients**. A duplicate MRN within the
laboratory is rejected.

**Roles:** Administrator and Technician create; all laboratory roles can
view. The current page does not provide patient edit/delete controls, although
some API operations exist.

### Orders: current interface limitation

**Path:** Clinical laboratory → **Orders**.

The page lists **Order Number**, **Patient Name**, **Status**, and **Created
At**. Use **Search by order number, patient, or status...** to filter. There
are no order creation, edit, or sample accessioning buttons in the current
React page.

The backend has order creation (`POST /orders`) for Administrators and
Technicians. It requires `order_number` and `patient_id`; status is optional
and accepts `PENDING`, `IN_PROGRESS`, or `COMPLETED`. The current React
interface does not expose that operation. Do not treat the Orders list as an
order-entry form. The API route is available in the backend API documentation
at `/docs` when that service is running.

## 7. Veterinary farms, flocks, and sample registration

These pages appear only for a veterinary laboratory.

### Farm management

**Path:** Veterinary laboratory → **Farms**.

Select **➕ Add New Farm**. **Farm Name** is required; **Location**,
**Contact Name**, and **Phone Number** are optional. Select **Save Farm**.
Existing rows show farm details and status; select **Edit**, then **Save
Changes** or **Cancel**. Use **Search farms...** to filter.

**Roles:** Administrator and Technician create/edit; all laboratory roles can
view. Active status is displayed but there is no UI control to change it.

### Flock management

**Path:** Veterinary laboratory → **Flocks**.

1. Select a farm in **Select Farm**.
2. Select **+ Add New Flock**.
3. Enter **Flock Number** and choose **Species**: **Chicken**, **Turkey**,
   **Duck**, or **Other**.
4. Optionally enter **Population** (zero or greater) and **House**.
5. Select **Save Flock**.

For an existing flock, select **Edit**, update the fields, and choose **Save
Changes** or **Cancel**. Use **Search flocks...** to filter. Flocks are listed
for one selected farm.

**Roles:** Administrator and Technician create/edit; all laboratory roles can
view. Active status is displayed but cannot be changed in the UI.

### Register veterinary samples

**Path:** Veterinary laboratory → **New Registration** (sidebar label;
page heading **New Veterinary Registration**).

1. Optionally complete **Suspected Disease or Condition**, **Suspected
   Pathogen**, and **Investigation Notes**.
2. Select required **Farm** and **Flock**. Use **➕ Add Farm** or **+ Add
   Flock** if necessary; those inline forms create and select the new record.
3. Under **Samples**, choose a required active **Sample Type** for each
   sample. The sample ID is generated automatically.
4. Under **Requested Tests / Diagnostic Investigations**, use **+ Add Test**
   to choose a catalog test. You may leave the test list empty when tests are
   not yet known. If a test row is added, select its required test. Use
   **Remove** to remove a sample/test row and **+ Add Another Sample** to add
   another sample.
5. Select **Register Samples**.

Farm, flock, and at least one sample with a sample type are required. On
success, the page displays the registration number, generated sample IDs,
sample types, and assigned tests (if any). Samples start at **RECEIVED**;
assigned tests start at **ORDERED**.

For each registered sample, use **Print Label** or **Print All Labels**. The
label contains registration number, sample ID, type, and a CODE128 barcode.
Printing opens a browser print window; allow pop-ups. Labels can only be
printed from the successful-registration display in the current UI.

**Roles:** Administrator and Technician. If no tests were selected during
accessioning, add them later in **Results** (see section 9).

## 8. Clinical/environmental registration and sample tracking

### Registration support limitations

The backend can create registrations and samples for clinical and
environmental laboratory types, but the React **New Registration** page is
rendered only for veterinary laboratories. Clinical patient creation is
available as described above; clinical order creation and subsequent sample
accessioning currently have no React forms. Environmental order/sample
accessioning likewise has no React entry form. These operations are API-only;
follow an organization-approved API procedure rather than assuming a screen
exists. Relevant backend operations are `POST /registrations/complete` and
`POST /samples`, both for Administrator/Technician roles:

- `POST /registrations/complete` requires a non-empty `samples` array. Each
  sample requires an active `sample_type_id` or a `sample_type` name; its
  `tests` list may be empty. A test can refer to an active `catalog_id` or
  provide `test_code` and `test_name`. For veterinary registrations the UI
  requires Farm and Flock; the API accepts them together or omits both.
  Clinical/environmental registrations must not include farm/flock IDs.
- `POST /samples` requires `sample_number` and exactly one parent:
  `order_id` or `registration_id`. Provide either an active `sample_type_id`
  or a `sample_type` name. Optional `status` accepts RECEIVED, PROCESSING,
  TESTING, or COMPLETED (default RECEIVED). Parent records and catalog entries
  must belong to the authenticated laboratory.

Use the API documentation and an approved local procedure for requests; these
API-only routes are not a substitute for a reviewed accessioning interface.

### Search and view samples

**Path:** Any laboratory workspace → **Samples**.

In **Search samples or scan a barcode and press Enter...**, type a sample
number or scan a barcode and press Enter. The list also filters as you type.
Select **View** beside a row to open **Sample Details**. Review sample ID,
type, status, received/updated employee and times when available, registration
or order information, and **Sample Activity Timeline**. Select **Close** or
the × button to dismiss the details.

**Roles:** all laboratory roles can read samples.

The separate `Sample Tracking` component in the source is not routed from the
current application, so it is not a navigation option. The current React UI
also has no button for advancing a sample through
`RECEIVED → PROCESSING → TESTING → COMPLETED`. The backend exposes
`PATCH /samples/{id}/status` for Administrators and Technicians, one step at a
time; completed samples cannot advance further. Do not infer a status change
from viewing a sample.

## 9. Assign tests and enter results

### Assign a catalog test

**Path:** Laboratory workspace → **Results** → **Assign a catalog test**.

For a sample without the needed test:

1. Choose **Sample**.
2. Choose **Catalog test**.
3. Select **Assign test**.

**Roles:** Administrator and Technician. Only active catalog tests that are
not already assigned to that sample can be selected. A duplicate assignment
is rejected. The assigned test appears under **Tests awaiting results**.

### Diagnostic investigation details

**Path:** **Results** → **Investigation details**.

Choose a **Registration or order**, then edit any of:

- **Suspected diseases or conditions (one per line)**
- **Investigation notes**
- **Preliminary findings**
- **Final conclusion**

Select **Save investigation**. An update is recorded in investigation history.
This form is available to Administrators, Technicians, and Reviewers. Only
registrations/orders with at least one sample are offered. The form does not
assign tests; use **Assign a catalog test** for that.

At initial veterinary accessioning, **Suspected Disease or Condition**,
**Suspected Pathogen**, and **Investigation Notes** are captured in
registration context. Use the investigation form for structured suspected
diseases, findings, and conclusion.

### Enter a qualitative or quantitative result

**Path:** **Results** → **Tests awaiting results** → **Enter result**.

For a catalog qualitative test, choose a value from **Qualitative result**.
For a catalog quantitative test, enter a number in **Result value**. The page
shows the configured **Unit** and **Reference** as guidance. Those catalog
values are applied by the backend. For a test without a catalog, enter
**Result value** and optionally **Unit** and **Reference range**.

Select **Save preliminary result**. A test can have one current result through
this UI; once a result exists it leaves **Tests awaiting results**. A saved
result starts in **PRELIMINARY** state.

**Roles:** Administrator and Technician. A qualitative result must match one
of the catalog's allowed values; a quantitative result must be numeric and
finite.

### Automatic interpretation

Quantitative catalog results use the test configuration captured when the
result is created:

- Below the configured reference minimum: **LOW**.
- Above the configured reference maximum: **HIGH**.
- Inside or on configured reference bounds: **NORMAL**.
- Below **Critical minimum** or above **Critical maximum**: marked
  **CRITICAL** in addition to the abnormal flag.

The backend uses strict comparisons for the outside bounds; equality to a
threshold is not outside it. One-sided bounds are supported. A result without
configured reference bounds may have no normal/low/high flag.

Qualitative values use the configured mapping. When no mapping exists, the
backend recognizes the common values **Positive**, **Negative**, **Detected**,
**Not Detected**, and **Inconclusive** (case-insensitive). Positive/Detected
are marked abnormal; Negative/Not Detected normal; Inconclusive is marked
inconclusive. Other custom choices may have no interpretation unless mapped.

The **Laboratory results** table highlights abnormal and critical rows and
shows result, flag, interpretation, status, and reference. Catalog changes do
not rewrite the interpretation snapshots on existing results.

## 10. Quality control records

### Record QC for a test

**Path:** **Results** → **QC requirements and records** → **Record a control
for a test**.

Administrators and Technicians:

1. Choose **Test**.
2. Choose an active **QC configuration** that applies to that test.
3. Enter **Observed value**.
4. Select **Record QC**.

The backend compares the observed value with the expected value. Numeric
values pass when the absolute difference is within tolerance (a missing
tolerance means exact numeric equality); non-numeric values compare without
case sensitivity. The application stores the result as **PASS** or **FAIL**
with operator and timestamp. The operator is the signed-in user and is not a
form field.

The UI shows the latest ten records with test, control type, operator, status,
and expiry/freshness indication. A pass must be for the same test and current
configuration version, recorded after the test was assigned, and still within
the configured validity period. A later failed record, stale record, or
unrelated control does not satisfy release.

**Roles:** Administrator and Technician record; all laboratory roles can
view. QC does not replace validated bench controls or local QC review.

## 11. Result submission, review, approval, rejection, and release

The result actions appear in **Results** → **Laboratory results**. Use the
search box **Search sample, registration, test, or result…** to locate a
record.

```text
DRAFT/PRELIMINARY ──Submit for review──> PENDING_REVIEW
                                             ├─Approve──> APPROVED ──Release──> RELEASED
                                             └─Reject (reason)──> REJECTED
                                                                         │
                                                        Submit for review┘
```

The UI creates **PRELIMINARY** results; **DRAFT** may exist through the API.

| Action | Button / role | Requirements and outcome |
|---|---|---|
| Submit | **Submit for review**; Administrator or Technician | Available on DRAFT, PRELIMINARY, or REJECTED. Moves to PENDING_REVIEW. |
| Review | **Approve** or **Reject**; Reviewer or Administrator | Available on PENDING_REVIEW. **Reject** prompts for a required reason. Approval records reviewer and time. Rejection records the reason and status. |
| Resubmit | **Submit for review**; Administrator or Technician | Available on REJECTED. Clears the prior rejection reason and returns to PENDING_REVIEW. |
| Release | **Release**; Reviewer or Administrator | Available on APPROVED only. Backend checks all required QC. On success, records releaser and time and locks the result. |

If release is blocked, the UI shows the QC requirement and state (for example
incomplete, failed, or stale). Record a new passing control against the
correct test/current configuration, then retry. A concurrent update or stale
workflow state can return HTTP 409; the UI attempts to refresh results and QC
before the user retries.

**Roles:** Administrator and Reviewer review/approve/reject/release;
Administrator and Technician submit.

## 12. Re-review legacy FINAL and correct a result

### Legacy `FINAL` records

**Path:** **Results** → **Laboratory results** → **Re-review legacy FINAL**.

Only Administrator and Reviewer see the action. It prompts for a non-empty
reason. On success, the record returns to **PENDING_REVIEW**, prior review and
release metadata are cleared, and the old values/reason are audited. Continue
through normal **Approve** and QC-gated **Release**. A legacy `FINAL` record
is not treated as a released result for report readiness.

### Correct an approved result

The current UI offers **Correct** only on **APPROVED** results and only to
Administrators and Reviewers. Selecting it prompts for **Corrected result
value** and a **Reason for this post-approval correction**. The value is
validated against its stored result type and allowed qualitative values.

The correction updates the existing result record, recalculates interpretation
from its stored configuration snapshot, sets the status to
**PENDING_REVIEW**, and records the before/after values and reason in audit
history. It must be reviewed, approved, and released again. **RELEASED** and
legacy **FINAL** results cannot be modified through the correction action;
the API returns a conflict rather than silently changing a released result.

## 13. Final report generation

**Path:** **Results** → **Registration reports** → **Print report**.

The report card is enabled only when the parent has at least one assigned test,
every assigned test has a released latest result, and required QC is currently
valid. The server repeats those checks; the browser's disabled button is not
the sole safeguard.

Select **Print report** and use the browser print dialog. Allow pop-ups. The
print view currently includes laboratory name, registration/order identifiers,
patient or farm/flock context when available, sample IDs/types, tests, methods,
result values/units, reference ranges, abnormal flags, interpretation,
reviewer and review time, investigation notes/findings/conclusion, and report
generation time.

It is a browser print view (which a user may choose to print or save as PDF);
the app does not create a signed PDF, email, transmit, or archive an externally
issued report. Laboratory address/contact details and formal signature fields
are not currently configured by the UI.

**Roles:** all laboratory roles can read reports; release permissions still
apply to results.

## 14. Audit history

### Laboratory audit page

**Path:** Laboratory workspace → **Audit History**. Administrator only.

Use **Action** to choose **All actions**, **Created**, **Updated**,
**Deleted**, or **Status changed**. Use **Employee** to filter by staff
username. Select **Clear filters** to reset. The page shows 25 events at a
time; use **Previous** and **Next** to page. Select **Details** on an event to
inspect its **Previous values** and **New values**. It shows event ID,
employee, action, record type/ID, and date/time.

### Per-result history

**Path:** **Results** → **Laboratory results** → **History**.

Available to laboratory roles with results access. Select **History** to
expand recorded result events and **Hide history** to collapse. This is
result-specific; it is not a replacement for the Administrator's full
laboratory audit page.

The app records audit entries for implemented mutations such as registration,
sample/test creation or status updates, catalog/QC changes, result workflow
changes, corrections, and investigation updates. Audit history represents
events the application records; it is not a record of every page view or
failed action.

## 15. Common errors and troubleshooting

| Message or symptom | What to check |
|---|---|
| **Invalid username or password** | Confirm username/password with the laboratory Admin. The account must be active and its laboratory active. There is no in-app password reset. |
| No active sample types or tests | Ask the laboratory Admin to add and activate the relevant entry in **Test & Sample Catalogs**. |
| Duplicate patient MRN, test code, sample type, sample number, or order number | Confirm you selected the correct existing record; uniqueness is enforced within the applicable scope. |
| Registration asks for Farm/Flock or sample type | Select active farm and flock, then select an active sample type for every sample. |
| Test cannot be assigned | Confirm the sample exists, the catalog test is active, and that test is not already assigned to the sample. |
| Invalid qualitative value or unit | Choose an allowed catalog value. Catalog unit is authoritative; do not enter a different unit. |
| Result cannot be released / QC conflict | Inspect **QC requirements and records** for the test. Record a current passing result after test assignment using the current configuration version. A failed, expired, old-version, or unrelated record is insufficient. |
| Result is locked | Released and legacy FINAL results are not directly editable. For legacy FINAL, use **Re-review legacy FINAL** if authorized. Corrections are available only for APPROVED, not RELEASED, results. |
| Report button disabled or report request rejected | Every assigned test needs a latest RELEASED result and each required QC must be current. Resolve every blocker shown on the report card. |
| Sign-in/role access denied | Ask an Administrator to verify the account's role and laboratory assignment. A hidden button is not authorization; backend permissions are authoritative. |
| Print window does not open | Allow pop-ups for the LIMS site and retry **Print Label**, **Print All Labels**, or **Print report**. |
| Sample status cannot be advanced in the UI | The current React interface has no status-change button. Only the API supports the sequential status transitions. |
| No order or clinical/environmental accessioning form | Those operations are not exposed in the current React UI. Do not assume the Orders or Samples list creates records. |

For unresolved problems, record the affected record ID, screen, role, action,
and exact displayed error, then contact the application's support owner. Do
not send passwords, secrets, or real patient data in a support request.
