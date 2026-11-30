"""Contacts that may be the same customer or vendor twice, and where documents went.

Lexware allows a second contact with the same name, and a later document then
attaches to either at random, which is the warning `create_contact` carries.
This recipe finds the pairs by fixed rules and shows where the documents went,
so the person can decide in the web app. It merges nothing: the API has no
call that removes or joins a contact.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from ._base import ENABLED, RULES, Prompt


class ContactDuplicates(Prompt):
    name = "contact_duplicates"
    title = "Duplicate contacts"

    def render(
        self,
        scope: Annotated[
            str,
            Field(description="customers, vendors, or left out for every contact."),
        ] = "",
    ) -> str:
        """Contacts that may be the same one twice, and which carries the documents."""
        return f"""Find contacts that may be the same customer or vendor \
twice. Scope: "{scope}". It is customers, vendors, or empty for every contact.

{ENABLED}

1. Call `search_contacts` with size 250 and page through to the end. With \
the scope customers pass role customer, with vendors role vendor, with an \
empty scope no role. Keep every row, archived ones included.
2. Group the rows by these fixed rules, so the same account always gives \
the same groups. Normalise each name: lower case, every run of spaces to one, \
punctuation dropped, and a legal form at the end dropped, such as GmbH, \
GmbH & Co. KG, UG, AG, KG, OHG, e.K., e.V., Inc. or Ltd. Rows with the same \
normalised name form a group. Rows that share an email address form a group \
as well, whatever their names. Two persons form a group when their first and \
last names are the same in either order.
3. For every group of two or more, call `search_vouchers` once per member \
with its `id` as contact_id and size 1, and read `totalElements` from the \
`page` block: that is how many documents hang on that member. One API call \
per member, nothing else is read.
4. Call `get_deeplink` with target contact for each member, which costs no \
API call.

Then report one block per group, the group with the most members first. \
Each member has a line with name, customer and vendor numbers, email, \
whether it is archived, the number of documents, and its link. Say which \
member carries the documents, and when two members both do, say so plainly, \
since a later document may attach to either. Then one line with how many \
contacts were read and how many groups were found. A group is a suspicion \
and not a fact: two companies may share a name, or two contacts a \
bookkeeper's address, so ask before anyone merges them. Merging or archiving \
a contact is a job for the web app, through the link.

{RULES}"""
