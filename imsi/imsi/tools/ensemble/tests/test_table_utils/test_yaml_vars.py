import pytest
from pydantic import ValidationError
from imsi.tools.ensemble.table_utils.table_model import YAMLVars
from imsi.tools.ensemble.table_utils.data_model import MemberLevelVars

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


@pytest.mark.parametrize(
    "config_data,expected",
    [
        (config_data_one, None),
        (config_data_one, ValidationError),
    ],
)
def test_yaml_vars_table_model(config_data, expected):
    member_level = MemberLevelVars(config_data=config_data["member_level"])
    if expected:
        with pytest.raises(expected):
            yaml_vars = YAMLVars(member_level=int)
    else:
        yaml_vars = YAMLVars(member_level=member_level)


@pytest.mark.parametrize(
    "config_data,expected",
    [
        (
            config_data_one,
            [
                {
                    "ver": "imsi-integration",  # this dict seems trivial but we are testing it's creating a list
                    "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
                    "fetch_method": "clone",
                    "machine": "ppp6",
                    "model": "canesm51_p1",
                    "runid": "run1",
                }
            ],
        ),
        (
            config_data_two,
            [
                {
                    "ver": "imsi-integration",  # this dict seems trivial but we are testing it's creating a list
                    "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
                    "fetch_method": "clone",
                    "machine": "ppp6",
                    "model": "canesm51_p1",
                    "runid": "run1",
                },
                {
                    "ver": "imsi-integration",  # this dict seems trivial but we are testing it's creating a list
                    "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
                    "fetch_method": "clone",
                    "machine": "ppp6",
                    "model": "canesm51_p1",
                    "runid": "run2",
                },
            ],
        ),
    ],
)
def test_yaml_vars_get_table(config_data, expected):
    member_level = MemberLevelVars(config_data=config_data["member_level"])
    yaml_vars = YAMLVars(member_level=member_level)
    expanded_config = yaml_vars.get_table()
    assert expanded_config == expected


# test missing runid
config_data_missing_runid = {
    "member_level": {
        "ver": "imsi-integration",  # git hash or branch name
        "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
        "fetch_method": "clone",
        "machine": "ppp6",
        "model": "canesm51_p1",
    }
}


def test_missing_runid():
    member_level = MemberLevelVars(
        config_data=config_data_missing_runid["member_level"]
    )
    yaml_table_vars = YAMLVars(
        member_level=member_level,
    )

    with pytest.raises(ValueError):
        yaml_table_vars.get_table()
