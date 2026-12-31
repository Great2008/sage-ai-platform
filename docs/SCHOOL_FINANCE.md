# SAGE School Finance

## Scope

School Finance supports institution administrators with fee schedules, student invoices, payment recording, receipts and outstanding-balance summaries.

## Fee schedules

- A schedule belongs to one school, class, academic session and term.
- Schools add itemised fee labels and Naira amounts, plus an optional due date.
- Publishing a schedule makes it available for invoice issuance.
- Invoice issuance creates at most one invoice per student per fee schedule.
- Only active school-managed roster students are invoiced in this milestone.

## Payments and receipts

- An institution administrator records a payment after confirming that the school has received it.
- Supported recorded methods are cash, bank transfer, POS, cheque and other.
- Partial payments are supported. A payment greater than the current outstanding balance is rejected.
- Every payment creates an immutable receipt record with a unique receipt number, amount, method, reference, timestamp and recording administrator.
- Invoice status moves from unpaid to part-paid or paid based on recorded payments.
- Receipts can be retrieved and printed from the finance workspace.

## Security and accounting boundaries

- Fee schedules, fee items, invoices and payment records are protected by institution-scoped row-level security.
- Composite foreign keys prevent invoices from referencing students or schedules belonging to another school.
- Payment receipts cannot be updated or deleted through the application role.
- This module records payments; it does not initiate bank/card/wallet transactions, escrow funds, or verify payment-provider settlement.
- Payments are recorded only after an authorised school administrator has confirmed receipt outside READS.
- This is not yet a parent-facing payment portal, and it does not reconcile bank statements automatically.
