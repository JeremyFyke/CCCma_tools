import pytest
from pydantic import ValidationError
from imsi.tools.ensemble.table_utils.table_model import TextTableVars
from imsi.tools.ensemble.table_utils.data_model import (
    MemberLevelVars,
    EnsembleLevelVars,
)

config_data_one = {
    "member_level": {
        "ver": "imsi-integration",  # git hash or branch name
        "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
        "fetch_method": "clone",
        "machine": "ppp6",
        "model": "canesm51_p1",
        "runid": ["run1"],
    }
}

config_data_two = {
    "member_level": {
        "ver": "imsi-integration",  # git hash or branch name
        "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
        "fetch_method": "clone",
        "machine": "ppp6",
        "model": "canesm51_p1",
        "runid": ["run1", "run2"],
    }
}

ensemble_config = {
    "user": "test_user",
    "run_directory": "./",
    "config_table": "tests/test_table_utils/config.yaml",
    "share_repo": True,
}

ensemble_config_txt_one = {
    "user": "test_user",
    "run_directory": "./",
    "config_table": "tests/test_table_utils/test_config.txt",
    "aliases": {"alias1": "banana"},
    "share_repo": True,
}

ensemble_config_with_aliases = {
    "user": "test_user",
    "run_directory": "./",
    "config_table": "tests/test_table_utils/test_config_alias.txt",
    "aliases": {"banana": "exp"},
    "share_repo": True,
}

ensemble_config_with_nested_aliases = {
    "user": "test_user",
    "run_directory": "./",
    "config_table": "tests/test_table_utils/test_config_alias_nested.txt",
    "aliases": {"banana": "exp", "apple": "one:two:three"},
    "share_repo": True,
}

ensemble_config_with_nested_alises_conflict = {
    "user": "test_user",
    "run_directory": "./",
    "config_table": "tests/test_table_utils/test_config_alias_nested_conflict.txt",
    "aliases": {"banana": "exp", "apple": "one:two:three"},
    "share_repo": True,
}

member_level_config_one = MemberLevelVars(config_data=config_data_one["member_level"])
ensemble_level_config = EnsembleLevelVars(**ensemble_config_txt_one)
ensemble_level_config_with_aliases = EnsembleLevelVars(**ensemble_config_with_aliases)
ensemble_level_config_with_nested_aliases = EnsembleLevelVars(
    **ensemble_config_with_nested_aliases
)
ensemble_level_config_with_nested_aliases_conflict = EnsembleLevelVars(
    **ensemble_config_with_nested_alises_conflict
)


@pytest.mark.parametrize(
    "config_data,ensemble_config,expected",
    [
        (config_data_one, ensemble_config, None),
        (config_data_one, ensemble_config, ValidationError),
    ],
)
def test_instantiation(config_data, ensemble_config, expected):
    member_level = MemberLevelVars(config_data=config_data["member_level"])
    ensemble_level = EnsembleLevelVars(**ensemble_config)
    if expected:
        with pytest.raises(expected):
            text_table_vars = TextTableVars(
                member_level=member_level, ensemble_level=int
            )
    else:
        text_table_vars = TextTableVars(
            member_level=member_level, ensemble_level=ensemble_level
        )


@pytest.mark.parametrize(
    "member_level,ensemble_level,expected",
    [
        (
            member_level_config_one,
            ensemble_level_config,
            {
                "runid": ["run-01", "run-02"],
                "exp": ["cmip6-piControl", "cmip6-piControl"],
            },
        ),
        (
            member_level_config_one,
            ensemble_level_config_with_aliases,
            {
                "runid": ["run-01", "run-02"],
                "exp": ["cmip6-piControl", "cmip6-piControl"],
            },
        ),
        (
            member_level_config_one,
            ensemble_level_config_with_nested_aliases,
            {
                "runid": ["run-01", "run-02"],
                "exp": ["cmip6-piControl", "cmip6-piControl"],
                "one": {"two": {"three": [1, 2]}},
            },
        ),
        (
            member_level_config_one,
            ensemble_level_config_with_nested_aliases_conflict,
            ValueError,
        ),
    ],
)
def test_read_table(member_level, ensemble_level, expected):
    if expected == ValueError:
        with pytest.raises(ValueError):
            text_table_vars = TextTableVars(
                member_level=member_level, ensemble_level=ensemble_level
            )
            text_table_vars.read_table()
    else:
        text_table_vars = TextTableVars(
            member_level=member_level, ensemble_level=ensemble_level
        )
        assert text_table_vars.read_table() == expected


@pytest.mark.parametrize(
    "member_level,ensemble_level,expected",
    [
        (
            member_level_config_one,
            ensemble_level_config,
            [
                {
                    "ver": "imsi-integration",
                    "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
                    "fetch_method": "clone",
                    "machine": "ppp6",
                    "model": "canesm51_p1",
                    "runid": "run-01",
                    "exp": "cmip6-piControl",
                },
                {
                    "ver": "imsi-integration",
                    "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
                    "fetch_method": "clone",
                    "machine": "ppp6",
                    "model": "canesm51_p1",
                    "runid": "run-02",
                    "exp": "cmip6-piControl",
                },
            ],
        ),
    ],
)
def test_get_table(member_level, ensemble_level, expected):
    text_table_vars = TextTableVars(
        member_level=member_level, ensemble_level=ensemble_level
    )
    assert text_table_vars.get_table() == expected
