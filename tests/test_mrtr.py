import secrets

import pytest

from cartographer import mrtr

HEAD = "a" * 40
REQUEST = mrtr.request_digest("map_repo", {"max_turns": 6, "root": "/tmp/click"})
OTHER = mrtr.request_digest("map_repo", {"max_turns": 9, "root": "/tmp/click"})


@pytest.fixture(autouse=True)
def no_shared_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(mrtr.SECRET_VARIABLE, raising=False)


def test_the_digest_does_not_depend_on_argument_order() -> None:
    assert mrtr.request_digest("map_repo", {"root": "/tmp/click", "max_turns": 6}) == REQUEST


def test_a_sealed_payload_comes_back_unchanged() -> None:
    state = mrtr.seal({"head": HEAD}, request=REQUEST)

    assert mrtr.unseal(state, request=REQUEST) == {"head": HEAD}


def test_an_edited_state_string_is_rejected() -> None:
    state = mrtr.seal({"head": HEAD}, request=REQUEST)
    edited = ("B" if state[0] == "A" else "A") + state[1:]

    with pytest.raises(mrtr.StateError, match="signature"):
        mrtr.unseal(edited, request=REQUEST)


def test_state_minted_by_another_process_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    state = mrtr.seal({"head": HEAD}, request=REQUEST)
    monkeypatch.setattr(mrtr, "PROCESS_SECRET", secrets.token_bytes(32))

    with pytest.raises(mrtr.StateError, match="signature"):
        mrtr.unseal(state, request=REQUEST)


def test_a_shared_secret_makes_state_portable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(mrtr.SECRET_VARIABLE, "shared-between-replicas")
    state = mrtr.seal({"head": HEAD}, request=REQUEST)
    monkeypatch.setattr(mrtr, "PROCESS_SECRET", secrets.token_bytes(32))

    assert mrtr.unseal(state, request=REQUEST) == {"head": HEAD}


def test_state_issued_for_a_different_request_is_rejected() -> None:
    state = mrtr.seal({"head": HEAD}, request=REQUEST)

    with pytest.raises(mrtr.StateError, match="different request"):
        mrtr.unseal(state, request=OTHER)


def test_state_outside_its_window_is_rejected() -> None:
    state = mrtr.seal({"head": HEAD}, request=REQUEST, now=1000.0)

    with pytest.raises(mrtr.StateError, match="expired"):
        mrtr.unseal(state, request=REQUEST, now=1000.0 + mrtr.TTL_SECONDS + 1)


def test_state_inside_its_window_is_accepted() -> None:
    state = mrtr.seal({"head": HEAD}, request=REQUEST, now=1000.0)

    assert mrtr.unseal(state, request=REQUEST, now=1000.0 + 1) == {"head": HEAD}


def test_an_answer_carrying_no_state_at_all_is_rejected() -> None:
    with pytest.raises(mrtr.StateError, match="without echoing request_state"):
        mrtr.unseal("", request=REQUEST)


def test_the_question_tells_the_caller_exactly_what_to_send_back() -> None:
    text = mrtr.input_required("which revision", ["HEAD abc123def456"], "SEALED")

    assert text.startswith("input required: which revision")
    assert "  HEAD abc123def456" in text
    assert text.endswith("SEALED")
