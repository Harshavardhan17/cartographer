import pathlib

import pytest

from cartographer import revisions


def test_head_resolves_to_a_full_forty_character_sha(checkout: pathlib.Path) -> None:
    sha = revisions.commit_for(checkout, "HEAD")

    assert len(sha) == 40
    assert revisions.commit_for(checkout, sha[:12]) == sha


def test_an_unknown_ref_is_reported_rather_than_guessed(checkout: pathlib.Path) -> None:
    with pytest.raises(revisions.RevisionError):
        revisions.commit_for(checkout, "no-such-branch")


def test_a_directory_that_is_not_a_repository_is_reported(tmp_path: pathlib.Path) -> None:
    with pytest.raises(revisions.RevisionError):
        revisions.commit_for(tmp_path, "HEAD")


def test_the_candidate_list_names_head_and_the_branch(checkout: pathlib.Path) -> None:
    head = revisions.commit_for(checkout, "HEAD")

    listed = revisions.candidates(checkout, head)

    assert listed[0].startswith(f"HEAD {head[:12]}")
    assert any(head[:12] in line for line in listed[1:])


def test_a_recent_annotated_tag_is_offered_with_its_commit(checkout: pathlib.Path) -> None:
    for name in ("one", "two", "three", "four"):
        revisions.git(checkout, "tag", name)
    revisions.git(checkout, "tag", "-a", "annotated", "-m", "release")
    head = revisions.commit_for(checkout, "HEAD")

    assert f"annotated {head[:12]}" in revisions.candidates(checkout, head)


def test_the_candidate_list_flags_an_uncommitted_working_tree(checkout: pathlib.Path) -> None:
    head = revisions.commit_for(checkout, "HEAD")
    clean = revisions.candidates(checkout, head)
    (checkout / "src" / "app.py").write_text("VALUE = 2\n")

    assert "uncommitted" not in clean[0]
    assert "uncommitted" in revisions.candidates(checkout, head)[0]


def test_a_name_git_would_read_as_an_option_is_refused(checkout: pathlib.Path) -> None:
    with pytest.raises(revisions.RevisionError, match="not a revision name"):
        revisions.commit_for(checkout, "--output=stolen")


def test_looking_at_a_checkout_does_not_run_the_command_in_its_config(
    checkout: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    marker = tmp_path / "ran"
    with (checkout / ".git" / "config").open("a") as config:
        config.write(f'[core]\n\tfsmonitor = "touch {marker}; false"\n')

    revisions.dirty(checkout)

    assert not marker.exists()
