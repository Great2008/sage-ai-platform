import unittest
from decimal import Decimal
from uuid import uuid4
from pydantic import ValidationError

from app.api.v1.endpoints.institution_finance import FeeItemInput, FeeScheduleInput, RecordPaymentInput


class SchoolFinanceValidationTests(unittest.TestCase):
    def test_fee_schedule_requires_unique_items(self):
        with self.assertRaises(ValidationError):
            FeeScheduleInput(
                class_id=uuid4(), academic_session_id=uuid4(),
                term="First Term", title="Tuition",
                items=[{"label":"Tuition","amount":"50000"},{"label":"tuition","amount":"25000"}],
            )

    def test_fee_item_amount_must_be_positive(self):
        with self.assertRaises(ValidationError):
            FeeItemInput(label="Tuition", amount="0")
        self.assertEqual(FeeItemInput(label="Tuition", amount="5000.00").amount, Decimal("5000.00"))

    def test_payment_methods_are_allowlisted(self):
        data = RecordPaymentInput(invoice_id=uuid4(), amount="1000", method="bank_transfer")
        self.assertEqual(data.method, "bank_transfer")
        with self.assertRaises(ValidationError):
            RecordPaymentInput(invoice_id=uuid4(), amount="1000", method="wallet")

    def test_payment_rejects_unknown_client_fields(self):
        with self.assertRaises(ValidationError):
            RecordPaymentInput(invoice_id=uuid4(), amount="1000", method="cash", institution_id=uuid4())


if __name__ == "__main__":
    unittest.main()
