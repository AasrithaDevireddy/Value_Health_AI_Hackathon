# ClaimWise Employee Expense Reimbursement Policy
**Version 1.1 | Synthetic hackathon policy | Effective for the demo dataset only**

## Purpose and scope
This policy defines the deterministic rules used by ClaimWise to review synthetic employee claims for meals, cabs, hotels and train travel. It is an engineering demonstration, not legal, tax, or actual employer guidance. All amounts are in Indian rupees (INR). Claims are assessed using the evidence supplied in the claim form and receipt.

## Definitions
- **Business purpose:** a concise description of the work activity supported by the expense.
- **Calendar day:** local expense date recorded on the claim.
- **Nightly hotel rate:** total hotel amount divided by the number of nights.
- **Prior approval:** documented authorisation recorded before the relevant travel/expense.
- **Duplicate:** same normalized vendor, bill number, expense date and amount.

## Numbered reimbursement rules

**R1 — Meals.** Meal reimbursement is capped at INR 800 per employee per calendar day. The system aggregates all meal claims for the same employee and date using a database `SUM` grouped by employee and date. A combined total above INR 800 is rejected.

**R2 — Cabs.** A cab is eligible only when the trip occurred after 21:00 or is a documented airport transfer. A missing time without airport evidence is returned for more information. A trip at or before 21:00 that is not an airport transfer is rejected.

**R3 — Hotels.** Hotel accommodation up to INR 4,000 per night is eligible. The nightly rate is total bill amount divided by the number of nights. A higher nightly rate requires documented prior approval; without it, the claim is returned for more information.

**R4 — Train travel.** Standard or AC train travel for a stated business purpose is eligible when the required receipt evidence is complete. Unsupported or unclear travel details are returned for more information.

**R5 — Receipt evidence.** Vendor, bill number, expense date and total amount are required. Missing fields, an unreadable receipt or an unclear total result in `NEEDS_INFO`; the system must not infer missing financial values.

**R6 — Duplicate bills.** A bill may be reimbursed once only. A match on normalized vendor, bill number, expense date and amount is a duplicate and is rejected. Duplicate checks cover the historical claims table and claims already submitted to the application.

**R7 — Business purpose.** Every expense must state a business trip purpose. If the purpose is missing, the claim is returned for more information.

## Proposed project extension rules (R8–R9)
The kickoff brief requires 2–3 additional rules and examples. The exact organiser-announced wording was not supplied with the project files. The following are **proposed, testable project extensions**, not a claim about the organisers' exact announcement. Replace or amend them if the organiser supplied different wording.

**R8 — Weekend manager note.** A claim dated Saturday or Sunday requires a manager note explaining the business necessity. If the note is missing, the claim is returned for more information.

**R9 — International travel approval.** A claim marked `INTERNATIONAL` requires documented prior approval. If approval is not recorded, the claim is returned for more information.

## Decision precedence and evidence
1. Missing required receipt evidence or unclear total → `NEEDS_INFO` under R5.
2. Missing business purpose → `NEEDS_INFO` under R7.
3. Duplicate invoice → `REJECT` under R6.
4. Proposed R8/R9 evidence requirements are checked before category-specific approval.
5. Category-specific limits and eligibility are checked under R1–R4.

The deterministic policy engine is the final authority. The LLM can explain retrieved policy passages and suggest missing information, but it cannot change a decision or authorise payment. Each stored decision includes its rule ID and reason and is accompanied by an audit event.

## Review and limitations
Human reviewers must verify extracted receipt fields. Synthetic records are not representative of real spending distributions. The R8/R9 extensions require organiser confirmation before being described as official hackathon rules. Policy thresholds are demonstration assumptions only.
