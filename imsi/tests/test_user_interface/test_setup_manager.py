import pytest
from pathlib import Path
from unittest.mock import patch
from pydantic import ValidationError
from imsi.user_interface.setup_manager import ValidatedSetupOptions, InvalidSetupConfig
import re

# Fixtures
@pytest.fixture
def mock_path_exists():
    """Fixture to mock Path.exists() method."""
    with patch.object(Path, "exists", return_value=True):
        yield


# Helper Function to generate common test inputs
def get_valid_inputs():
    return {
        "runid": "valid-runid",
        "repo": "https://gitlab.com/cccma/canesm/",
        "ver": "imsi-integration",
        "exp": "experiment",
        "model": "model-xyz",
        "fetch_method": "clone",
        "seq": "sequence",
        "machine": "machine-01",
        "flow": "flow-abc",
        "postproc": "bananas!"
    }


# Test cases for field validation
@pytest.mark.parametrize(
    "runid, should_raise",
    [
        ("valid-runid", False),
        ("invalid_runid!", True),
        ("runid_with_uppercase", True),
        ("short", False),
        ("run-id-with-hyphen-09", False),
    ],
)
def test_validate_runid(runid, should_raise):
    data = get_valid_inputs()
    data["runid"] = runid
    if should_raise:
        with pytest.raises(InvalidSetupConfig, match="Your runid --->"):
            ValidatedSetupOptions(**data)
    else:
        options = ValidatedSetupOptions(**data)
        assert options.runid == runid


@pytest.mark.parametrize(
    "repo, should_raise",
    [
        ("https://gitlab.com/cccma/canesm.git", False),
        ("git@github.com:user/repo.git", True),  # doesn't exist!
        ("invalid_repo_url", True),
        ("", True),
    ],
)
def test_validate_git_clone(repo, should_raise):
    data = get_valid_inputs()
    data["repo"] = repo
    if should_raise:
        with pytest.raises(
            InvalidSetupConfig
        ):
            ValidatedSetupOptions(**data)
    else:
        options = ValidatedSetupOptions(**data)
        assert options.repo == repo


@pytest.mark.parametrize(
    "fetch_method, ver, should_raise",
    [
        ("clone", "imsi-integration", False),
        ("clone", None, True),
        ("link", None, False),
        ("copy", None, False),
        ("invalid_method", None, True),
    ],
)
def test_validate_fetch_method(fetch_method, ver, should_raise):
    data = get_valid_inputs()
    data["fetch_method"] = fetch_method
    data["ver"] = ver
    if should_raise:
        with pytest.raises(
            InvalidSetupConfig
        ):
            ValidatedSetupOptions(**data)
    else:
        options = ValidatedSetupOptions(**data)
        assert options.fetch_method == fetch_method


@pytest.mark.parametrize(
    "fetch_method, ver, should_raise",
    [
        ("clone", "imsi-integration", False),
        ("clone", None, True),
        ("link", "imsi-integration", True),
        ("copy", "imsi-integration", True),
        ("link", None, False),
        ("copy", None, False),
    ],
)
def test_error_if_version_unused_or_used(fetch_method, ver, should_raise):
    data = get_valid_inputs()
    data["fetch_method"] = fetch_method
    data["ver"] = ver

    if should_raise:
        with pytest.raises(InvalidSetupConfig):
            ValidatedSetupOptions(**data)
    else:
        options = ValidatedSetupOptions(**data)
        assert options.fetch_method == fetch_method
        assert options.ver == ver


# Test missing required fields
@pytest.mark.parametrize("missing_field", ["runid", "repo", "fetch_method", "exp"])
def test_missing_required_fields(missing_field):
    data = get_valid_inputs()
    data.pop(missing_field, None)

    with pytest.raises(ValidationError, match=f"{missing_field}"):
        ValidatedSetupOptions(**data)


@pytest.mark.parametrize(
    "ver, should_raise",
    [
        ("imsi-integration", False),
        ("bad-branch-yolo", True),  # pretty sure nobody will name a branch this ;)
    ],
)
def test_validate_branch(ver, should_raise):
    data = get_valid_inputs()
    data["ver"] = ver
    if should_raise:
        with pytest.raises(
            InvalidSetupConfig, match="Remote branch" 
        ):
            ValidatedSetupOptions(**data)
    else:
        options = ValidatedSetupOptions(**data)
        assert options.ver == ver