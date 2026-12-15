# LIMS Platform Hands-On Training Guide

## Training-only notice

This exercise uses fictional data for interface training only. The example
test, values, controls, and interpretations are **illustrative, not validated
laboratory procedures or acceptance criteria**. Do not use them for real
diagnostic work. Replace all examples with laboratory-approved methods,
reference limits, QC targets, and access controls before operational use.

## Exercise goals

By the end, a trainee should be able to create a veterinary laboratory,
configure users and catalogs, register a poultry sample, assign a test,
record passing illustrative QC, enter and review a result, release it, print
a report, and inspect its history.

## Fictional exercise data

| Item | Training value |
|---|---|
| Laboratory | North Field Training Poultry Lab |
| Laboratory type | Veterinary |
| Farm | Cedar Hollow Training Farm |
| Flock | TRN-FLOCK-01 |
| Species / population / house | Chicken / 800 / House A |
| Sample type | Training cloacal swab |
| Test code / name | TRN-PCR-01 / Training Avian Target PCR |
| Result type | Qualitative |
| Allowed result values | Detected; Not Detected; Inconclusive |
| Interpretation mappings | Detected=Detected; Not Detected=Not Detected; Inconclusive=Inconclusive |
| Positive-control expected value | Detected |
| Negative-control expected value | Not Detected |
| Validity | 24 hours |
| Example sample result | Not Detected |

These labels do not represent any particular pathogen, assay, or validated
clinical interpretation.

## Before starting

- Have an authorized, pre-provisioned Super Admin account for the setup stage.
- Use only training accounts and fictitious information. Do not include real
  patient or client details.
- Choose unique usernames and emails for the training tenant; use passwords
  of at least 12 characters without recording them in this guide.
- Allow browser pop-ups for printing.
- For a realistic review exercise, create separate Technician and Reviewer
  accounts. The software allows an Administrator to perform both entry and
  review; separate users are a training practice, not an enforced restriction.

## Exercise workflow

```text
Super Admin creates tenant + Admin
                ↓
Admin creates Technician/Reviewer and configures catalogs
                ↓
Admin/Technician creates farm, flock, and sample registration
                ↓
Assign test → configure/record QC → enter preliminary result
                ↓
Reviewer reviews → approves → releases
                ↓
Print report → inspect history
```

## Part A — Create the training laboratory

1. Sign in as Super Admin. The **LIMS Platform Administration** screen should
   open.
2. Select **+ Create Laboratory**.
3. Enter `North Field Training Poultry Lab`.
4. Choose **Veterinary** in **Laboratory Type**.
5. Select **Create Laboratory**.
6. Under **Select Laboratory**, choose the new lab and verify its name, type,
   and active status.
7. Select **+ Add Laboratory Administrator**.
8. Enter a unique training username/email and a training-only password of at
   least 12 characters. Select **Create Administrator**.
9. Select **Logout**, then sign in using the new lab Admin account.

**Checkpoint:** The veterinary sidebar includes **New Registration**, **Farms**,
**Flocks**, **Orders**, **Samples**, and **Results**.

## Part B — Create training staff

1. Open **Manage Employees**.
2. Select **+ Add Employee**.
3. Create one employee with **Select Role** = **Technician**; use unique
   fictional account details and select **Create Employee**.
4. Repeat for a second employee with **Select Role** = **Reviewer**.
5. Select **View Employees** and confirm both roles.

For the remainder, use the Technician account for accessioning, QC, and result
entry, and the Reviewer account for review and release. The Admin remains
available to configure the tenant.

## Part C — Configure sample type and test

1. As Admin, open **Test & Sample Catalogs**.
2. Under **Sample types**, enter `Training cloacal swab` and select **Add
   sample type**.
3. In **Laboratory test catalog**, enter:
   - **Test code:** `TRN-PCR-01`
   - **Test name:** `Training Avian Target PCR`
   - **Category:** `Training`
   - **Testing method (optional):** `Illustrative molecular method`
   - **Result type:** **Qualitative**
   - **Unit (optional):** leave blank
   - **Allowed result values:** `Detected`, `Not Detected`, `Inconclusive`
     (one per line)
   - **Qualitative interpretations:** the mappings in the exercise data,
     one per line using `value=interpretation`
4. Select **Add test**.
5. Verify both entries are active in their lists.

Do not treat the example method or values as a real validated assay.

## Part D — Create farm, flock, and accession sample

1. Sign out and sign in as the Technician.
2. Open **Farms** → **➕ Add New Farm**.
3. Enter **Farm Name** = `Cedar Hollow Training Farm`. Optionally use
   fictional location/contact details. Select **Save Farm**.
4. Open **Flocks**, select the new farm in **Select Farm**, and select
   **+ Add New Flock**.
5. Enter **Flock Number** = `TRN-FLOCK-01`; choose **Chicken**; enter
   **Population** = `800` and **House** = `House A`. Select **Save Flock**.
6. Open **New Registration**.
7. Enter optional training-only text in **Suspected Disease or Condition**,
   **Suspected Pathogen**, and **Investigation Notes** only if useful; do not
   name a real disease investigation.
8. Choose the training farm and flock.
9. Under **Samples**, choose **Training cloacal swab**.
10. Leave the initial **Requested Tests / Diagnostic Investigations** list
    empty to exercise the unknown-at-registration path.
11. Select **Register Samples**.
12. Record the displayed registration number and automatically generated
    sample ID in your exercise notes.
13. Select **Print Label** (or **Print All Labels**) and verify the barcode
    and sample ID in the print preview; cancel printing if no physical label
    is needed.

**Checkpoint:** Registration exists; sample status is RECEIVED; no test was
initially assigned.

## Part E — Assign test and configure illustrative QC

1. Open **Results**.
2. In **Assign a catalog test**, choose the generated sample under **Sample**
   and `TRN-PCR-01 — Training Avian Target PCR` under **Catalog test**.
3. Select **Assign test**. Verify the test appears under **Tests awaiting
   results**.
4. As Admin, open the same **Results** page and scroll to **QC requirements
   and records**.
5. In **Configure a laboratory QC requirement**, choose the training test in
   **Test catalog**; leave **Method** blank.
6. Set **Control type** to **Positive control**, **Expected value** to
   `Detected`, **QC validity (hours)** to `24`, and leave **Required before
   result release** checked. Select **Save QC requirement**.
7. Repeat with **Control type** = **Negative control** and **Expected value**
   = `Not Detected`.
8. Verify both requirements are active, required, and targeted to the
   training test.

## Part F — Record the QC controls and enter the result

1. Sign in as Technician and return to **Results** → **QC requirements and
   records**.
2. In **Record a control for a test**, choose the assigned training test,
   choose the Positive control configuration, enter observed value
   `Detected`, and select **Record QC**.
3. Repeat with the Negative control configuration and observed value
   `Not Detected`.
4. Verify both records show PASS and are current. The records must be made
   after test assignment and before expiry.
5. Under **Tests awaiting results**, find the training test and select
   **Enter result**.
6. Choose **Not Detected** in **Qualitative result**, then select **Save
   preliminary result**.
7. In **Laboratory results**, verify value, status PRELIMINARY, and the
   displayed interpretation/flag. The mock mapping is only for practicing
   the UI.

## Part G — Submit, review, approve, and release

1. As Technician, select **Submit for review** on the training result.
2. Sign out and sign in as Reviewer.
3. Open **Results** and locate the PENDING_REVIEW record.
4. Review the sample, test, result value, reference/flag, and interpretation.
   Select **History** if you want to inspect recorded workflow events.
5. Select **Approve**.
6. Select **Release**. The backend verifies that both required QC records
   remain current and passing.
7. Verify result status is RELEASED.

If release is blocked, read the displayed QC blocker and check that each
record is for this exact test, current configuration version, created after
test assignment, and within 24 hours. Do not weaken the QC requirement to
complete the exercise; correct the training data and record a new QC pass.

## Part H — Print and inspect the report

1. On **Results**, locate **Registration reports** and the training
   registration.
2. Confirm the card says all tests are released with current required QC.
3. Select **Print report** and inspect the browser print view.
4. Verify the registration, sample/type, test/method, result, interpretation,
   reviewer/time, investigation fields, and generated timestamp.
5. Print or save a training copy only if needed; mark it as training material.
6. As Admin, open **Audit History**. Filter by employee or action if useful,
   select **Details** on relevant events, and inspect before/after values.
7. As any role with result access, use **History** on the result for its
   result-specific timeline.

## Optional practice — Rejected result

Use a separate test record if available. A Reviewer can select **Reject** on a
PENDING_REVIEW result only after entering a reason. The Technician can then
select **Submit for review** on the REJECTED result. Never reject the only
training result if you still need it for report completion.

## Training limitations to remember

- Clinical order creation and clinical/environmental accessioning have no
  current React forms.
- The Samples page searches and displays records; the UI does not advance
  sample statuses. The source's standalone Sample Tracking page is not
  connected to navigation.
- Test status changes and employee deactivation/password reset are not
  available in the current UI.
- Reports are browser print views, not signed or automatically archived
  reports.
- The application does not enforce a separate reviewer from the person who
  entered a result.
- Training pass/fail examples and interpretations do not validate a real
  control, method, or diagnostic conclusion.
