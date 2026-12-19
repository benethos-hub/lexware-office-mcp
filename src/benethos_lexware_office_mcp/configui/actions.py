"""What each form on the pages does, as plain functions.

An action takes the installation it edits and the submitted form, and
answers with a :class:`Reply`. ``None`` means there is no such action, which
the handler answers as a 404.

**A form that goes through answers with a redirect** and one message, which
the next page shows once: Post/Redirect/Get, so a reload repeats nothing.
What that page needs beyond the files - the ticks of a loaded profile, the
block to unfold - travels beside the message as ``view``. **A refused form
comes back at once**, with what was typed and the reason at the top, as a
400. A write the operating system refused is a 500, with the same page.

Nothing here knows about HTTP. By the time an action runs, the handler in
:mod:`.app` has checked the ``Host``, the ``Origin`` and the token, and
whatever an action answers it sends as it is. That split is what lets an
action be read, and changed, without the guards in the way.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import logbook
from ..errors import ConfigError
from ..policy import known_tools, writing
from ..settings import LOG_LEVELS, load_settings, new_bearer_token
from ..settings.envfile import literal, update_env_file
from ..settings.locations import TOOL_POLICY_NAME
from ..settings.parse import credential
from . import pages, probe, transfer
from .pages import Message, Page
from .profiles import Profile, ProfileError
from .state import (
    API_KEY,
    BEARER_KEY,
    EDITABLE_KEYS,
    LIST_KEYS,
    LOG_LEVEL_KEY,
    OLD_UPLOAD_DIR_KEY,
    POLICY_KEY,
    UPLOAD_DIRS_KEY,
    Installation,
    file_fields,
    list_items,
    list_text,
)

__all__ = [
    "Action",
    "Form",
    "Reply",
    "check",
    "export",
    "field",
    "permissions",
    "save_bearer",
    "save_key",
    "save_settings",
]

# A parsed form: every field a list, because `parse_qs` allows repeats and the
# checkbox per tool relies on that.
Form = dict[str, list[str]]

# Where each form sends the browser once it went through.
_CREDENTIALS = "/credentials"
_PERMISSIONS = "/permissions"
_SETTINGS = "/settings"


@dataclasses.dataclass(frozen=True)
class Reply:
    """What an action answers with.

    Exactly one of three: ``redirect``, the address to go to next, with the
    ``message`` and the ``view`` that page shows once - ``page``, shown at
    once with ``status``, which is how a refusal answers - or ``body``, a
    file to download under the name ``download``.
    """

    redirect: str | None = None
    message: Message | None = None
    view: dict[str, Any] = dataclasses.field(default_factory=dict)
    page: Page | None = None
    status: int = 200
    body: bytes = b""
    download: str | None = None


Action = Callable[[Installation, Form], Reply | None]


def check(inst: Installation, form: Form) -> Reply:
    account, text = probe.check(inst.settings)
    message = Message(text, "err") if account is None else Message.found(text, account)
    return Reply(redirect=_CREDENTIALS, message=message)


def save_key(inst: Installation, form: Form) -> Reply:
    key = field(form, "api_key")
    skip_check = bool(form.get("unchecked"))
    here = pages.credentials(inst, unchecked=skip_check)
    if not key:
        return _done(
            _CREDENTIALS, "Kein Schlüssel eingegeben, nichts geändert.", "warn"
        )

    try:
        credential(key, name=API_KEY)
    except ConfigError as exc:
        return _refused_by_server(here, exc)

    verified: probe.Account | None = None
    if not skip_check:
        probe_settings = dataclasses.replace(inst.settings, api_key=key)
        verified, message = probe.check(probe_settings, keep=False)
        if verified is None:
            logbook.configui.key_refused()
            return _back(here, f"Nicht gespeichert. {message}")

    failed = _write_env(inst, {API_KEY: key}, here)
    if failed is not None:
        return failed
    if verified is not None:
        probe.remember(verified)
    logbook.configui.key_saved(inst.env_path.name, verified is not None)
    suffix = (
        " Ungeprüft übernommen."
        if verified is None
        else f" Geprüft, das Konto lautet {verified.label}."
    )
    return _written(
        inst,
        _CREDENTIALS,
        f"Schlüssel nach {inst.env_path} geschrieben.{suffix}"
        + _still_overridden(inst, API_KEY, "ihn"),
    )


def save_bearer(inst: Installation, form: Form) -> Reply:
    """Write the HTTP token, or make one. Never write an empty one.

    Empty means "leave alone" for the API key, where the field is blank by
    design. Here the field shows what is set, so blank can only mean the
    value was cleared - and a cleared token is a server that stops serving on
    its next start.
    """
    typed = {BEARER_KEY: field(form, "bearer")}
    if field(form, "action") == "generate":
        token = new_bearer_token()
        done = "Neues Token erzeugt und gespeichert."
    else:
        token = typed[BEARER_KEY]
        if not token:
            return _back(
                pages.credentials(inst, typed=typed),
                "Nicht gespeichert: ein leeres Token wäre kein Token. "
                "Der Server startet den HTTP-Transport dann nicht.",
            )
        try:
            credential(token, name=BEARER_KEY)
        except ConfigError as exc:
            return _refused_by_server(pages.credentials(inst, typed=typed), exc)
        done = "Token gespeichert."

    failed = _write_env(inst, {BEARER_KEY: token}, pages.credentials(inst, typed=typed))
    if failed is not None:
        return failed
    logbook.configui.token_saved(
        inst.env_path.name, field(form, "action") == "generate"
    )
    return _written(
        inst,
        _CREDENTIALS,
        f"{done} Ein laufender Server übernimmt es beim nächsten Start, "
        "jeder Client braucht es dann neu." + _still_overridden(inst, BEARER_KEY, "es"),
    )


def save_settings(inst: Installation, form: Form) -> Reply:
    current = inst.file_env()
    fields = file_fields(current)

    def sent(key: str) -> str:
        """What the form says for ``key``, a list's rows as its text."""
        if key in LIST_KEYS:
            return list_text(key, form.get(key, []))
        return field(form, key)

    def shown(key: str) -> str:
        """What the page showed for ``key``, a list read the way it is sent."""
        value = fields.get(key, "").strip()
        if key in LIST_KEYS:
            return list_text(key, list_items(key, value))
        return value

    # The form sends every field, blank ones included. A blank one clears a
    # value the file holds, and for a key the file does not carry there is
    # nothing to clear - writing `KEY=` for it would only clutter the file.
    # Nor is a field that says what the field showed a change.
    submitted = {
        key: value
        for key in EDITABLE_KEYS
        if key in form
        and ((value := sent(key)) or key in current)
        and value != shown(key)
    }
    # An upload directory under the older name is moved into the list by
    # any save of this page, changed or not. Left in the file, a directory
    # deleted in the field would come back at the next load.
    moving = bool(current.get(OLD_UPLOAD_DIR_KEY, "").strip())
    if moving and UPLOAD_DIRS_KEY not in submitted:
        moved = (
            sent(UPLOAD_DIRS_KEY)
            if UPLOAD_DIRS_KEY in form
            else fields.get(UPLOAD_DIRS_KEY, "")
        )
        if moved or UPLOAD_DIRS_KEY in current:
            submitted[UPLOAD_DIRS_KEY] = moved
    if not submitted and not moving:
        return _done(_SETTINGS, "Nichts geändert, also nichts geschrieben.")
    typed = {key: sent(key) for key in EDITABLE_KEYS if key in form}
    # The one setting the server does not refuse: an unknown log level
    # falls back to the default rather than stopping a start. Written from
    # here it would be stored, shown as that default, and never take effect.
    level = submitted.get(LOG_LEVEL_KEY, "")
    if level and level.upper() not in LOG_LEVELS:
        return _back(
            pages.settings(inst, typed=typed),
            f"Nicht gespeichert: {LOG_LEVEL_KEY} kennt nur "
            f"{', '.join(LOG_LEVELS)}, nicht {level}.",
        )
    # Validated by the same code the server uses, so a value accepted here
    # cannot be one that stops the server from starting later.
    proposed = {**current, **submitted}
    removed = (OLD_UPLOAD_DIR_KEY,) if moving else ()
    for key in removed:
        proposed.pop(key, None)
    # The file being written and the policy file this interface works on are
    # named, so the check compares them as a start would. Neither is read.
    named = dict(proposed)
    if not named.get(POLICY_KEY):
        named[POLICY_KEY] = str(inst.policy_path)
    try:
        load_settings(env=named, env_file=inst.env_path, cwd=inst.cwd)
    except ConfigError as exc:
        return _refused_by_server(pages.settings(inst, typed=typed), exc)
    written = {
        key: literal(value) if key == UPLOAD_DIRS_KEY else value
        for key, value in submitted.items()
    }
    failed = _write_env(
        inst, written, pages.settings(inst, typed=typed), remove=removed
    )
    if failed is not None:
        return failed
    logbook.configui.settings_saved(inst.env_path.name, [*submitted, *removed])
    count = len(submitted)
    text = (
        f"{count} {'Einstellung' if count == 1 else 'Einstellungen'} "
        f"nach {inst.env_path} geschrieben."
    )
    if moving:
        text += f" {OLD_UPLOAD_DIR_KEY} wurde in {UPLOAD_DIRS_KEY} übernommen."
    return _written(inst, _SETTINGS, text)


@dataclasses.dataclass(frozen=True)
class _Ticks:
    """The boxes a permissions form was sent with, as names and as flags."""

    inst: Installation
    chosen: list[str]
    flags: dict[str, bool]

    def page(self, opened: str = "") -> Page:
        """The page again as it was sent, for a refusal, and only then:
        measuring what the tools cost builds a server."""
        return pages.permissions(self.inst, flags=self.flags, opened=opened)


def permissions(inst: Installation, form: Form) -> Reply | None:
    """One form, seven buttons: the button's value says which."""
    chosen = [name for name in form.get("tool", []) if name in known_tools()]
    ticks = _Ticks(inst, chosen, {name: name in chosen for name in known_tools()})
    actions: dict[str, Callable[[], Reply]] = {
        "save": lambda: _save_policy(inst, ticks),
        "load": lambda: _load_profile(inst, form, ticks),
        "profile-save": lambda: _save_profile(inst, form, ticks),
        "profile-overwrite": lambda: _overwrite_profile(inst, form, ticks),
        "profile-delete": lambda: _delete_profile(inst, form, ticks),
        "policy-export": lambda: export(inst),
        "policy-import": lambda: _import_policy(inst, form, ticks),
    }
    action = actions.get(field(form, "action"))
    return None if action is None else action()


def _save_policy(inst: Installation, ticks: _Ticks) -> Reply:
    """Write the file. The one action here that changes what a server does."""
    chosen, flags = ticks.chosen, ticks.flags
    try:
        inst.policy.save(flags)
    except (OSError, ValueError) as exc:
        return _failed_write(ticks.page(), inst.policy_path, exc)
    writers = sorted(writing(chosen))
    logbook.configui.policy_saved(inst.policy_path, len(chosen), len(flags), writers)
    text = f"{len(chosen)} von {len(flags)} Tools aktiv."
    if writers:
        text += (
            f" Davon dürfen {len(writers)} echte Buchhaltungsdaten ändern: "
            + ", ".join(writers)
            + "."
        )
    return _done(_PERMISSIONS, text, "warn" if writers else "ok")


def _load_profile(inst: Installation, form: Form, ticks: _Ticks) -> Reply:
    name = field(form, "profile")
    profile = inst.profiles.get(name)
    if profile is None:
        return _back(ticks.page("profiles"), f"Kein Profil namens {name}.")
    known = list(known_tools())
    newer = profile.newer_tools(known)
    unknown = profile.unknown(known)
    text = (
        f"Profil {profile.name} geladen, {len(profile.tools)} Tools. "
        "Noch nichts geschrieben — dafür oben rechts auf „Rechte speichern“."
    )
    text += _left_out(newer, "sind neuer als das Profil", unknown, "nicht mehr")
    return _done(_PERMISSIONS, text, "warn", flags=profile.flags(known))


def _save_profile(inst: Installation, form: Form, ticks: _Ticks) -> Reply:
    """Create a profile under a new name, and only under a new one.

    A name that is already taken is refused rather than silently replacing
    what is there. Case and spacing do not distinguish two profiles: "nur
    lesend" beside "Nur lesend" is a duplicate a person cannot tell apart in
    the list, which sorts case-insensitively. Overwriting has a button of its
    own.
    """
    name = field(form, "profile_name")
    clash = inst.profiles.find(name)
    if clash is not None:
        return _back(
            ticks.page("profiles"),
            f"Es gibt schon ein Profil namens „{clash.name}“. Oben "
            "auswählen und überschreiben, oder einen anderen Namen nehmen.",
        )
    return _store_profile(inst, name, ticks, replaced=False)


def _overwrite_profile(inst: Installation, form: Form, ticks: _Ticks) -> Reply:
    """Replace the selected profile with what is ticked right now."""
    name = field(form, "profile")
    if inst.profiles.get(name) is None:
        return _back(ticks.page("profiles"), f"Kein Profil namens {name}.")
    return _store_profile(inst, name, ticks, replaced=True)


def _store_profile(
    inst: Installation, name: str, ticks: _Ticks, *, replaced: bool
) -> Reply:
    """Save what is ticked under ``name``, which the caller has checked."""
    try:
        profile = inst.profiles.save(name, ticks.chosen, known_tools())
    except ProfileError as exc:
        return _back(ticks.page("profiles"), str(exc))
    except OSError as exc:
        return _failed_write(ticks.page("profiles"), inst.profiles.path, exc)
    logbook.configui.profile_saved(profile.name, len(profile.tools), replaced)
    return _done(
        _PERMISSIONS,
        f"Profil {profile.name} {'überschrieben' if replaced else 'angelegt'}, "
        f"{len(profile.tools)} Tools. Die Rechtedatei selbst ist unverändert.",
        flags=ticks.flags,
        opened="profiles",
    )


def _delete_profile(inst: Installation, form: Form, ticks: _Ticks) -> Reply:
    name = field(form, "profile")
    try:
        gone = inst.profiles.delete(name)
    except OSError as exc:
        return _failed_write(ticks.page("profiles"), inst.profiles.path, exc)
    if not gone:
        return _back(ticks.page("profiles"), f"Kein Profil namens {name}.")
    logbook.configui.profile_deleted(name)
    return _done(
        _PERMISSIONS,
        f"Profil {name} gelöscht.",
        flags=ticks.flags,
        opened="profiles",
    )


# --- carrying the policy file ----------------------------------------------


def export(inst: Installation) -> Reply:
    """The policy in effect as a download, written the way a save writes it.

    Not the bytes on disk: a file edited by hand may leave tools out, carry
    names that are no tool, or say ``1`` for ``true``. The download says
    what the server makes of it, one flag for every tool it knows.
    """
    return Reply(
        body=transfer.dumps(inst.policy.as_map()).encode("utf-8"),
        # The name the file has on disk, so a download can simply replace one.
        download=TOOL_POLICY_NAME,
    )


def _import_policy(inst: Installation, form: Form, ticks: _Ticks) -> Reply:
    """Read a policy file into the form. Saving is still a separate act.

    The rule is the one `--tools sync` follows: a tool the file does not name
    stays **off**, because that is what an unmentioned tool means everywhere
    else in this project. A file written before a tool existed therefore
    leaves it switched off rather than guessing, and how many those are is
    said out loud instead of being left to be noticed.
    """
    text = field(form, "bundle")
    try:
        arriving = transfer.parse(text)
    except transfer.TransferError as exc:
        return _back(ticks.page("policy"), str(exc))

    known = known_tools()
    # Read as a profile that knew exactly the tools the file names: what is
    # on is a flag, and a tool the file does not name is one newer than it,
    # the same question a loaded profile answers.
    imported = Profile(
        name="",
        tools=tuple(name for name, on in arriving.items() if on),
        known=tuple(arriving),
    )
    flags = imported.flags(known)
    newer = imported.newer_tools(known)
    # Every name in the file, on or off, unlike a profile's own question.
    unknown = sorted(name for name in arriving if name not in known)

    on = sum(flags.values())
    text_out = (
        f"Rechtedatei eingelesen, {on} von {len(known)} Tools angehakt. "
        "Geschrieben ist noch nichts — dafür oben rechts auf „Rechte speichern“."
    )
    text_out += _left_out(newer, "nennt die Datei nicht", unknown, "hier nicht")
    return _done(_PERMISSIONS, text_out, "warn", flags=flags, opened="policy")


# --- small helpers ---------------------------------------------------------


def _left_out(newer: list[str], why_off: str, unknown: list[str], gone: str) -> str:
    """How a loaded profile or an imported file ends: what stays off, and why.

    ``newer`` are tools it did not know, which stay off for the reason
    ``why_off`` gives, and ``unknown`` names in it that are no tool, which
    ``gone`` says are not there.
    """
    text = ""
    if newer:
        text += (
            f" {len(newer)} Tools {why_off} und bleiben deshalb aus: "
            + ", ".join(newer)
            + "."
        )
    if unknown:
        text += f" Übergangen, weil es sie {gone} gibt: {', '.join(unknown)}."
    return text


def _still_overridden(inst: Installation, key: str, it: str) -> str:
    """The warning a save ends with when a variable outranks what it wrote."""
    if not inst.shadowed(key):
        return ""
    return f" Achtung: eine Umgebungsvariable setzt {it} weiterhin außer Kraft."


def _done(address: str, text: str, kind: str = "ok", **view: Any) -> Reply:
    """A form that went through: on to ``address``, with one message."""
    return Reply(redirect=address, message=Message(text, kind), view=view)


def _back(page: Page, text: str, status: int = 400) -> Reply:
    """A form shown again at once, with the reason at the top.

    400 for what the form sent, 500 for a write the operating system
    refused, which :func:`_failed_write` decides.
    """
    return Reply(page=page, message=Message(text, "err"), status=status)


def _refused_by_server(page: Page, exc: ConfigError) -> Reply:
    """A value the server would refuse, in the server's own words.

    Quoted rather than translated: a German paraphrase here would be a second
    copy of a rule that lives in settings/, and the two would part company on
    the first change.
    """
    return _back(page, f"Nicht gespeichert, der Server würde das ablehnen: {exc}")


def _write_env(
    inst: Installation,
    updates: dict[str, str],
    page: Page,
    *,
    remove: tuple[str, ...] = (),
) -> Reply | None:
    """Write ``updates`` into the ``.env``: ``None``, or ``page`` saying why not."""
    try:
        update_env_file(inst.env_path, updates, remove=remove)
    except (OSError, ValueError) as exc:
        return _failed_write(page, inst.env_path, exc)
    return None


def _written(inst: Installation, address: str, text: str) -> Reply:
    """The answer to a write that happened, with the settings read back."""
    refused = _reloaded(inst)
    return _done(address, f"{text}{refused}", "err" if refused else "ok")


def _reloaded(inst: Installation) -> str:
    """Read the settings back after a write, and say it if they are refused.

    What was just written was checked, or is a key or a token. Another value
    in the file, or in the environment, can still be one the server refuses,
    and reading the settings back is where that shows. The write happened,
    so the page says so and quotes the server's reason, rather than the
    request ending without an answer.
    """
    try:
        inst.reload()
    except ConfigError as exc:
        return f" Der Server würde die Einstellungen trotzdem ablehnen: {exc}"
    return ""


def field(form: Form, name: str) -> str:
    """One single-valued field of a form, stripped, empty when absent."""
    return form.get(name, [""])[0].strip()


def _failed_write(page: Page, path: Path, exc: OSError | ValueError) -> Reply:
    """A file not written, said on ``page``. A refused value is quoted.

    One sentence for the three files this interface writes. The path is
    shown: this page is read by the person sitting at the machine, who is the
    one who can do something about a directory they do not own. A value the
    file format cannot hold is the form's fault, a 400, and a directory
    nobody may write to is not, a 500.

    Called exactly where a write failed, so it is also where stderr hears of
    it.
    """
    logbook.configui.write_failed(path, exc)
    if isinstance(exc, ValueError):
        return _back(page, f"Nicht gespeichert: {exc}")
    return _back(page, f"Konnte {path} nicht schreiben: {exc.strerror or exc}", 500)
