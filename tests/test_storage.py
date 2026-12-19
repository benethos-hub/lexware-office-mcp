"""Where a download lands on disk: the name it gets, and what is never overwritten."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from benethos_lexware_office_mcp.errors import ValidationError
from benethos_lexware_office_mcp.files import storage
from benethos_lexware_office_mcp.settings import Settings
from helpers import (
    PDF,
)


def test_the_servers_filename_is_used_when_it_is_ordinary() -> None:
    name = storage.suggested_name(
        "inline; filename=invoice-2026-014.pdf;", "fallback.pdf"
    )
    assert name == "invoice-2026-014.pdf"


def test_the_encoded_filename_is_decoded_before_it_is_made_safe() -> None:
    """Read as it stood, every percent sign became an underscore."""
    name = storage.suggested_name(
        "attachment; filename*=UTF-8''Rechnung%20RE-1%2B2.pdf",
        "fallback.pdf",
    )
    assert name == "Rechnung_RE-1_2.pdf"


def test_the_encoded_filename_wins_over_the_plain_one() -> None:
    """RFC 6266: the plain one is there for clients that cannot decode."""
    name = storage.suggested_name(
        "attachment; filename=\"plain.pdf\"; filename*=UTF-8''encoded.pdf",
        "fallback.pdf",
    )
    assert name == "encoded.pdf"


def test_an_encoded_filename_cannot_smuggle_a_path_either() -> None:
    name = storage.suggested_name(
        "attachment; filename*=UTF-8''..%2F..%2Fetc%2Fpasswd",
        "fallback.pdf",
    )
    assert name == "passwd"


@pytest.mark.parametrize("charset", ["x-unknown", "idna"])
def test_a_charset_that_cannot_decode_the_name_reads_it_as_utf_8(
    charset: str,
) -> None:
    """``idna`` is a codec Python knows, and one that refuses to replace."""
    name = storage.suggested_name(
        f"attachment; filename*={charset}''a%20b.pdf", "f.pdf"
    )
    assert name == "a_b.pdf"


def test_a_filename_that_is_a_path_is_reduced_to_its_last_part() -> None:
    """Content-Disposition is written by the server, so it is untrusted."""
    name = storage.suggested_name(
        'attachment; filename="../../../etc/passwd"', "fallback.pdf"
    )
    assert name == "passwd"
    assert "/" not in name


def test_a_windows_path_is_stripped_too() -> None:
    """The separator that matters is not always the platform's own."""
    name = storage.suggested_name(
        'attachment; filename="..\\\\..\\\\windows\\\\system32\\\\x.pdf"',
        "fallback.pdf",
    )
    assert name == "x.pdf"
    assert "\\" not in name


def test_unusual_characters_are_replaced() -> None:
    """A filename that reaches the disk should be boring."""
    name = storage.suggested_name(
        'attachment; filename="Rechnung 2026 (final) & copy.pdf"',
        "f.pdf",
    )
    assert all(c.isalnum() or c in "._-" for c in name), name
    assert name.endswith(".pdf")


@pytest.mark.parametrize(
    "name", ["CON.pdf", "con.pdf", "NUL", "com1.xml", "LPT9.pdf", "aux.tar.gz"]
)
def test_a_windows_device_name_is_not_used_as_is(name: str) -> None:
    """On Windows `CON.pdf` is the console, not a file."""
    cleaned = storage.suggested_name(f'attachment; filename="{name}"', "f.pdf")

    assert cleaned.split(".")[0].upper() not in storage._DEVICES
    assert cleaned.endswith(name)


def test_a_long_name_is_shortened_before_its_extension() -> None:
    """The extension decides how the file is listed, read back and pruned."""
    title = "Rechnung_" + "x" * 117
    name = storage.suggested_name(f'attachment; filename="{title}.pdf"', "f.pdf")

    assert name.endswith(".pdf")
    assert len(name) == storage.MAX_NAME
    assert name.startswith("Rechnung_xxx")


@pytest.mark.parametrize(
    "name", ["a" * 120, "b" * 116 + ".pdf", "c" * 130, "d" * 100 + "." + "e" * 30]
)
def test_a_name_without_a_short_extension_is_cut_as_before(name: str) -> None:
    cleaned = storage.suggested_name(f'attachment; filename="{name}"', "f.pdf")

    assert cleaned == name[: storage.MAX_NAME]


def test_a_name_that_merely_starts_like_a_device_is_left_alone() -> None:
    name = storage.suggested_name('attachment; filename="CONTRACT.pdf"', "f.pdf")
    assert name == "CONTRACT.pdf"


def test_a_useless_filename_falls_back_to_the_callers_own() -> None:
    assert storage.suggested_name('attachment; filename=".."', "f.pdf") == ("f.pdf")
    assert storage.suggested_name("", "f.pdf") == "f.pdf"


def test_a_download_never_replaces_an_existing_file(tmp_path: Path) -> None:
    """Overwriting last month's invoice with this month's is worse than failing."""
    first = storage.save(b"one", "invoice.pdf", tmp_path)
    second = storage.save(b"two", "invoice.pdf", tmp_path)

    assert first.name == "invoice.pdf"
    assert second.name == "invoice-2.pdf"
    assert first.read_bytes() == b"one"
    assert second.read_bytes() == b"two"


def test_the_download_directory_is_created(tmp_path: Path) -> None:
    target = tmp_path / "not" / "there" / "yet"
    assert storage.directory_for(Settings(download_path=target)) == target
    assert target.is_dir()


def test_a_name_taken_between_the_check_and_the_write_is_not_overwritten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another download claims the name after it looked free. The file it
    wrote survives, and this one moves to the next name."""
    real_open = Path.open

    def racing_open(self: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if self.name == "invoice.pdf" and "x" in mode and not self.exists():
            self.write_bytes(b"the other download")
        return real_open(self, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", racing_open)

    saved = storage.save(b"this download", "invoice.pdf", tmp_path)

    assert saved.name == "invoice-2.pdf"
    assert (tmp_path / "invoice.pdf").read_bytes() == b"the other download"
    assert saved.read_bytes() == b"this download"


def test_a_write_that_fails_halfway_leaves_no_file_behind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Half a file under the name would be listed and block its reuse."""
    real_open = Path.open

    class Full:
        def __init__(self, handle: Any) -> None:
            self.handle = handle

        def __enter__(self) -> Full:
            return self

        def __exit__(self, *exc: object) -> None:
            self.handle.close()

        def write(self, content: bytes) -> int:
            self.handle.write(content[:512])
            raise OSError(28, "No space left on device")

    def full_disk(self: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        handle = real_open(self, mode, *args, **kwargs)
        return Full(handle) if "x" in mode else handle

    monkeypatch.setattr(Path, "open", full_disk)
    with pytest.raises(OSError, match="No space left"):
        storage.save(PDF * 100, "invoice.pdf", tmp_path)
    monkeypatch.undo()

    assert not (tmp_path / "invoice.pdf").exists()
    assert storage.save(PDF, "invoice.pdf", tmp_path).name == "invoice.pdf"


def test_reusing_a_copy_that_already_carries_a_counter(tmp_path: Path) -> None:
    """The match may be behind a name that was itself pushed aside once."""
    storage.save(b"january", "invoice.pdf", tmp_path)
    numbered = storage.save(b"february", "invoice.pdf", tmp_path)

    again = storage.save(b"february", "invoice.pdf", tmp_path)

    assert again == numbered
    assert len(list(tmp_path.iterdir())) == 2


@pytest.mark.parametrize("name", ["../outside.pdf", "..%2Foutside.pdf", ".."])
def test_resolve_never_leaves_the_directory(tmp_path: Path, name: str) -> None:
    inside = tmp_path / "downloads"
    inside.mkdir()
    (tmp_path / "outside.pdf").write_bytes(PDF)

    assert storage.resolve(name, inside) is None


@pytest.mark.parametrize("target", ["outside", "settings"])
def test_a_name_that_resolves_elsewhere_is_not_a_download(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: str
) -> None:
    """A link in the directory, to a file outside it or to a settings file.

    The name passes every check as written, so only the look at where it
    resolves to refuses it.
    """
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    (downloads / "invoice.pdf").write_bytes(PDF)
    outside = tmp_path / "outside.pdf"
    outside.write_bytes(PDF)
    (downloads / ".env").write_text("LXO_MCP_PAGE_SIZE=50\n", encoding="utf-8")
    to = outside if target == "outside" else downloads / ".env"
    given = downloads / "invoice.pdf"
    real_resolve = Path.resolve

    def resolved(self: Path, strict: bool = False) -> Path:
        return to if self == given else real_resolve(self, strict)

    monkeypatch.setattr(Path, "resolve", resolved)

    assert storage.resolve("invoice.pdf", downloads) is None


# -- the check every upload passes ------------------------------------------
#
# Both sources refuse a large file or a foreign type before they get here,
# so these hold `accepted` to its own word: it is the check that holds if a
# source someday forgets its early one.


def test_the_upload_check_refuses_more_than_five_mebibytes() -> None:
    with pytest.raises(ValidationError, match="is 5.0 MiB"):
        storage.accepted(
            b"x" * (storage.MAX_UPLOAD + 1),
            "big.pdf",
            "application/pdf",
            label="big.pdf",
        )


def test_the_upload_check_takes_exactly_five_mebibytes() -> None:
    content = b"x" * storage.MAX_UPLOAD

    upload = storage.accepted(content, "edge.pdf", "application/pdf", label="edge.pdf")

    assert upload.content is content


@pytest.mark.parametrize("content_type", ["image/gif", "text/html", ""])
def test_the_upload_check_refuses_a_type_the_api_does_not_take(
    content_type: str,
) -> None:
    with pytest.raises(ValidationError, match="The API does not accept"):
        storage.accepted(PDF, "a.pdf", content_type, label="a.pdf")


@pytest.mark.parametrize(
    "source",
    [
        r"\\server\share\receipt.pdf",
        "//server/share/receipt.pdf",
        r"\/server\share\receipt.pdf",
        r"\\server@8080\share\receipt.pdf",
        r"  \\server\share\receipt.pdf",
        r"\\server",
        "//",
    ],
)
def test_a_network_path_outside_the_upload_share_is_refused(source: str) -> None:
    with pytest.raises(ValidationError, match="A network path is read only"):
        storage.read_upload(source, ())
    with pytest.raises(ValidationError, match="A network path is read only"):
        storage.read_upload(source, (Path(r"\\other\share"),))
    with pytest.raises(ValidationError, match="A network path is read only"):
        storage.read_upload(source, (Path("/srv/inbox"), Path("/srv/belege")))


def test_a_network_path_on_the_upload_share_is_read_like_any_other(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The operator chose that share, so the usual checks take over there."""
    monkeypatch.setattr(Path, "resolve", lambda self, strict=False: self)
    monkeypatch.setattr(Path, "is_file", lambda self: False)

    with pytest.raises(ValidationError, match="No file at"):
        storage.read_upload(
            "//server/share/inbox/receipt.pdf", (Path("//server/share"),)
        )
    # Windows compares a share without regard to case, and so does the check.
    with pytest.raises(ValidationError) as excinfo:
        storage.read_upload(r"\\SERVER\share\receipt.pdf", (Path(r"\\server\Share"),))
    assert "network path" not in str(excinfo.value)
    # One directory on the share is enough, whichever place it has.
    with pytest.raises(ValidationError, match="No file at"):
        storage.read_upload(
            "//server/share/inbox/receipt.pdf",
            (Path("/srv/inbox"), Path("//server/share/inbox")),
        )


def test_a_network_path_is_refused_before_the_file_system_sees_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With local directories only, nothing may touch the share, not even to
    find out that the file is outside them."""

    def never_touch_the_share(*_: Any, **__: Any) -> Any:
        raise AssertionError("the file system was asked about a network path")

    for name in ("resolve", "is_file", "stat"):
        monkeypatch.setattr(Path, name, never_touch_the_share)

    with pytest.raises(ValidationError, match="A network path is read only"):
        storage.read_upload(
            r"\\server\share\receipt.pdf", (Path("/srv/inbox"), Path("/srv/belege"))
        )


def test_a_local_path_is_not_taken_for_a_network_path(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="No file at"):
        storage.read_upload(str(tmp_path / "missing.pdf"), (tmp_path,))


def test_a_file_in_the_second_of_two_directories_is_read(tmp_path: Path) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (second / "receipt.pdf").write_bytes(PDF)

    upload = storage.read_upload(str(second / "receipt.pdf"), (first, second))

    assert upload.content == PDF


def test_a_file_in_none_of_the_directories_is_refused_without_naming_them(
    tmp_path: Path,
) -> None:
    first, second, elsewhere = (tmp_path / name for name in ("a", "b", "elsewhere"))
    for directory in (first, second, elsewhere):
        directory.mkdir()
    (elsewhere / "receipt.pdf").write_bytes(PDF)

    with pytest.raises(ValidationError, match="is outside the directories") as excinfo:
        storage.read_upload(str(elsewhere / "receipt.pdf"), (first, second))

    assert str(tmp_path) not in str(excinfo.value)


def test_a_way_out_of_one_directory_into_none_is_refused(tmp_path: Path) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (tmp_path / "receipt.pdf").write_bytes(PDF)

    with pytest.raises(ValidationError, match="is outside the directories"):
        storage.read_upload(str(first / ".." / "receipt.pdf"), (first, second))


def test_a_directory_that_cannot_be_resolved_matches_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken, good = tmp_path / "broken", tmp_path / "good"
    good.mkdir()
    (good / "receipt.pdf").write_bytes(PDF)
    real_resolve = Path.resolve

    def resolved(self: Path, strict: bool = False) -> Path:
        if self == broken:
            raise OSError("not there to look at")
        return real_resolve(self, strict)

    monkeypatch.setattr(Path, "resolve", resolved)

    assert storage.read_upload(str(good / "receipt.pdf"), (broken, good)).content == PDF
    with pytest.raises(ValidationError, match="is outside the directories"):
        storage.read_upload(str(good / "receipt.pdf"), (broken,))


# -- the file read for an upload ---------------------------------------------


def test_the_file_that_was_checked_is_the_file_that_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checked resolved and read as given, a link swapped in between was
    followed. The path as given stands for such a link here: it resolves to
    the receipt, and what lies at it by now is something else."""
    receipt = tmp_path / "receipt.pdf"
    receipt.write_bytes(PDF)
    given = tmp_path / "link.pdf"
    given.write_bytes(b"%PDF-1.4 swapped in after the check")
    real_resolve = Path.resolve

    def resolved(self: Path, strict: bool = False) -> Path:
        return receipt if self == given else real_resolve(self, strict)

    monkeypatch.setattr(Path, "resolve", resolved)

    upload = storage.read_upload(str(given), (tmp_path,))

    assert upload.content == PDF
    # What the caller called the file, which is what a refusal names too.
    assert upload.name == "link.pdf"


@pytest.mark.parametrize(
    ("allowed", "answer"),
    [(True, "is outside the directories"), (False, "No file at")],
)
def test_a_path_that_cannot_be_resolved_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, allowed: bool, answer: str
) -> None:
    """A loop of links: with directories named it is outside every one of
    them, and without it is no file."""
    receipt = tmp_path / "receipt.pdf"
    receipt.write_bytes(PDF)
    real_resolve = Path.resolve

    def looping(self: Path, strict: bool = False) -> Path:
        if self == receipt:
            raise RuntimeError("Symlink loop")
        return real_resolve(self, strict)

    monkeypatch.setattr(Path, "resolve", looping)

    with pytest.raises(ValidationError, match=answer):
        storage.read_upload(str(receipt), (tmp_path,) if allowed else ())


def test_a_file_that_grew_after_it_was_measured_is_not_loaded_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    big = tmp_path / "big.pdf"
    big.write_bytes(b"x" * (storage.MAX_UPLOAD + 4096))
    real_fstat = storage.os.fstat
    read: list[int] = []

    class Measured:
        """The file as it was a moment ago: a regular one of ten bytes."""

        def __init__(self, descriptor: int) -> None:
            self.st_mode = real_fstat(descriptor).st_mode
            self.st_size = 10

    real_open = Path.open

    def counting(self: Path, *args: Any, **kwargs: Any) -> Any:
        handle = real_open(self, *args, **kwargs)
        real_read = handle.read

        def bounded(size: int = -1) -> bytes:
            content: bytes = real_read(size)
            read.append(len(content))
            return content

        monkeypatch.setattr(handle, "read", bounded, raising=False)
        return handle

    monkeypatch.setattr(storage.os, "fstat", Measured)
    monkeypatch.setattr(Path, "open", counting)

    with pytest.raises(ValidationError, match="big.pdf is larger than 5 MiB"):
        storage.read_upload(str(big), ())

    assert read == [storage.MAX_UPLOAD + 1]


def test_a_directory_is_no_file_to_upload(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="No file at"):
        storage.read_upload(str(tmp_path), ())


@pytest.mark.parametrize("with_directory", [True, False])
@pytest.mark.parametrize(
    "source", ["receipt.pdf", "inbox/receipt.pdf", "./receipt.pdf"]
)
def test_a_relative_path_is_refused_though_a_file_is_there(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str, with_directory: bool
) -> None:
    """It would be read from wherever the process was started, which over
    stdio the client chooses."""
    (tmp_path / "inbox").mkdir()
    (tmp_path / "receipt.pdf").write_bytes(PDF)
    (tmp_path / "inbox" / "receipt.pdf").write_bytes(PDF)
    monkeypatch.chdir(tmp_path)

    with pytest.raises(ValidationError, match="is not a full path"):
        storage.read_upload(source, (tmp_path,) if with_directory else ())


def test_a_path_from_the_home_directory_is_a_full_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "receipt.pdf").write_bytes(PDF)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))

    assert storage.read_upload("~/receipt.pdf", ()).content == PDF
