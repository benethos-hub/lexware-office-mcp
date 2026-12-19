"""One document by its number: contact, lines, payments, files and link."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from ._base import ENABLED, RULES, Prompt


class FindDocument(Prompt):
    name = "find_document"
    title = "Find a document"

    def render(
        self,
        number: Annotated[
            str,
            Field(
                description="The document number as printed on it, for "
                "example RE0001, matched in full."
            ),
        ],
    ) -> str:
        """One document by its number: contact, lines, payments, files and link."""
        return f"""Find the document with the number "{number}" and report \
everything about it.

{ENABLED}

1. Call `search_vouchers` with the number as voucher_number, which matches \
in full and ignores case. When nothing matches, say so and stop: a dunning \
cannot be found this way at all, and a mistyped number finds nothing either, \
so suggest checking the number. When several match, the number is in use \
more than once: list them with type, date and contact and ask which one is \
meant before going on.
2. Read the document by its `voucherType`. For invoice, creditnote, \
quotation, orderconfirmation, deliverynote and downpaymentinvoice call \
`get_sales_document` with that type as document_type and the `id` as \
document_id. For salesinvoice, salescreditnote, purchaseinvoice and \
purchasecreditnote call `get_voucher` with the `id` as voucher_id.
3. For every type but quotation, orderconfirmation and deliverynote, call \
`get_payments` with the same id: it says whether it was paid and what is \
still open.
4. When the document carries a `contactId`, call `get_contact` with it, for \
who the other party is and how to reach them.
5. Call `get_deeplink`, which costs no API call: the target is the document \
type for invoice (invoice), creditnote (credit-note), quotation (quotation), \
orderconfirmation (order-confirmation), deliverynote (delivery-note) and \
downpaymentinvoice (down-payment-invoice), and voucher for the bookkeeping \
types.

Three API calls after the search, which costs one per page.

Then report in this order. What it is: type, status, number, date and due \
date, and for a quotation its `expirationDate`. Who: the contact with name, \
customer and vendor numbers, email address and phone from the record, or \
that the document names no contact. What: for a sales document the line \
items as a table with quantity, unit price and line total, for a bookkeeping \
voucher the booked lines with their posting category ids and tax, then the \
totals per currency. Money: the payment status, the paid and the open \
amount, and each recorded payment with date and amount. Files: the ids of \
the attached files, or that a sales document is rendered on request. \
`download_document` fetches that PDF and `download_file` a stored file, each \
only when the person asks, since each costs an API call. Related: the \
entries in `relatedVouchers`, for instance the invoice an order confirmation \
became, each with a link when its type is known. End with the link to the \
document itself.

{RULES}"""
