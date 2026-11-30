"""Uploaded receipts not yet booked, each read and compared with its voucher.

`upload_file` files every receipt as an unchecked voucher that someone has to
fill in. This recipe puts the receipt and the voucher side by side: what the
paper says, what the record says, and what the record still lacks. It is the
one recipe that reads a file, and it changes nothing: filling the voucher in
is the person's decision.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from ._base import ENABLED, RULES, Prompt


class UncheckedReceipts(Prompt):
    name = "unchecked_receipts"
    title = "Receipts to check"

    def render(
        self,
        limit: Annotated[
            str,
            Field(
                description="How many receipts to read, as a number. Ten if left out."
            ),
        ] = "",
    ) -> str:
        """Uploaded receipts not yet booked, each compared with its voucher."""
        return f"""Check the receipts that were uploaded but not yet booked \
against what their vouchers record. Receipts to read: "{limit}". When it is \
empty, read ten.

{ENABLED}

1. Call `search_vouchers` with voucher_status unchecked, sort voucherDate,ASC \
and size 25, oldest first, and take the first rows up to the number asked. \
Note how many unchecked vouchers there are in all, from `totalElements` in \
the `page` block.
2. For each of them in order, call `get_voucher` with its `id`: it carries \
the recorded fields and in `files` the ids of its receipts. Call \
`download_file` with the first of those ids, then `read_download` with the \
uri it reports, so the receipt is in front of you. A PDF arrives as \
pictures of its pages, an XRechnung as text. A voucher without a file is \
listed as such and read no further. Each voucher costs two API calls, the \
list one more, and `read_download` none.
3. Read from the receipt what a person would read: who issued it, its date, \
its number, the gross total and the currency. Compare them with \
`voucherDate`, `voucherNumber`, `totalGrossAmount` and the voucher's \
currency. When the voucher carries a `contactId`, call `get_contact` with it \
for the name, one more call, and compare that too. Without one, the contact \
is missing.
4. Call `get_deeplink` with target voucher for each, which costs no API call.

Then report one block per voucher in the order read, with its link: what \
matches, what differs, with the receipt's value and the voucher's side by \
side, and what the voucher lacks that the receipt shows, such as the \
contact, the number, the date or the amount. A receipt whose text cannot be \
read, a blurred photo or an empty page, is listed as unread, never guessed. \
Then one line: how many were read, how many match in full, and how many \
unchecked vouchers remain beyond those read. Change nothing: filling a \
voucher in is the person's decision, in the web app through the link or in a \
step they ask for afterwards.

{RULES}"""
