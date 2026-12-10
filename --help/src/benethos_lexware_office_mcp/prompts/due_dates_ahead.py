"""What falls due in the coming weeks, owed to the company and owed by it.

Open items looks back, overdue first. This recipe looks ahead: the open
documents of both directions by the week of their due date, and the invoices
the recurring templates will issue, marked as expected rather than issued.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from ._base import ENABLED, RULES, Prompt


class DueDatesAhead(Prompt):
    name = "due_dates_ahead"
    title = "Due dates ahead"

    def render(
        self,
        weeks: Annotated[
            str,
            Field(
                description="How many weeks ahead to look, as a number. Six "
                "if left out."
            ),
        ] = "",
    ) -> str:
        """What falls due in the coming weeks, both ways, week by week."""
        return f"""Show what falls due in the coming weeks, owed to the company \
and owed by it. Weeks ahead: "{weeks}". When it is empty, look six weeks \
ahead.

{ENABLED}

1. Fix today's date. Week one starts on the Monday of the current week, and \
every week runs from Monday to Sunday. The week of a document is the week of \
its `dueDate`.
2. Call `search_vouchers` with voucher_status open and size 250, and page \
through to the end. Open covers what is overdue as well. Leave out every row \
whose `voucherType` is quotation, orderconfirmation or deliverynote: an open \
quotation owes nothing.
3. Sort the rest by direction. invoice, salesinvoice and downpaymentinvoice \
are owed to the company, and creditnote and salescreditnote reduce that. \
purchaseinvoice is owed by the company, and purchasecreditnote reduces that.
4. Call `get_recurring_templates` with size 250. A template whose \
`executionStatus` says it still runs will issue an invoice on the \
`nextExecutionDate` in its `recurringTemplateSettings`. For each such \
template whose next run falls within the weeks asked, read it by id with \
`get_recurring_templates` for its `totalPrice`, one API call each, for up to \
ten templates. List any beyond the tenth without an amount and say so.

Then report one table per direction, owed to the company and owed by it, \
with a row per week: the week's dates, the number of documents, and the sum \
of `openAmount` per currency. Documents already overdue today form a row of \
their own on top, marked overdue, not spread over the weeks. A row without \
`openAmount` counts with its `totalAmount`, marked as such. A template's \
invoice counts in the week of its `nextExecutionDate` with the gross amount \
of its `totalPrice`, marked as expected rather than issued, and when the \
template's `finalize` is false it is marked as leaving a draft, since nothing \
falls due until someone issues it. Below each table, the ten largest items by \
open amount with contact, number, due date and amount, each with a link from \
`get_deeplink`, which costs no API call: the target is the document type for \
invoice (invoice), creditnote (credit-note) and downpaymentinvoice \
(down-payment-invoice), and voucher for the bookkeeping types. End with one \
line per currency over the whole span: the sum owed to the company, the sum \
owed by it, and the difference between the two.

{RULES}"""
