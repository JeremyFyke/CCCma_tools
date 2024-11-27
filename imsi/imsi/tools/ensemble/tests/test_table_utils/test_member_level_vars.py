import pytest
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

good_multiple_lists = {
    "member_level": {
    "ver": "imsi-integration",  # git hash or branch name
    "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
    "fetch_method": "clone",
    "machine": "ppp6",
    "model": "canesm51_p1",
    "runid": ["run1", "run2"],
    "param": {
        "param1": [1, 2]
    },
    "another_param":
        {"another_another_param": [1, 2]}
    }
}

bad_multiple_lists = {
    "member_level": {
    "ver": "imsi-integration",  # git hash or branch name
    "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
    "fetch_method": "clone",
    "machine": "ppp6",
    "model": "canesm51_p1",
    "runid": ["run1", "run2"],
    "param": {
        "good_param": [1, 2]
    },
    "another_param":
        {"another_bad_param": [1]}
    }
}

config_data_no_lists = {
    "member_level": {
    "ver": "imsi-integration",  # git hash or branch name
    "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
    "fetch_method": "clone",
    "machine": "ppp6",
    "model": "canesm51_p1",
    "runid": "run1",
    }
}

@pytest.mark.parametrize("config_data,expected", [
    (config_data_one, 1),
    (config_data_two, 2),
]
)
def test_ensemble_size_property(config_data, expected):
    member_level = MemberLevelVars(config_data=config_data)
    assert member_level.ensemble_size == expected

@pytest.mark.parametrize("config_data,expected", [
    (good_multiple_lists, None),
    (bad_multiple_lists, ValueError),
])
def test_check_list_size_equal(config_data, expected):
    member_level = MemberLevelVars(config_data=config_data)
    if expected:
        with pytest.raises(expected):
            member_level.get_listed_vars()
    else:
        member_level.get_listed_vars()

@pytest.mark.parametrize("config_data,extracted_list", [
        (config_data_one, {('member_level', 'runid'): ["run1"]}),
        (config_data_two, {('member_level', 'runid'): ["run1", "run2"]}),
        (good_multiple_lists, {
            ('member_level', 'runid'): ["run1", "run2"],
            ('member_level', 'param', 'param1'): [1, 2],
            ('member_level', 'another_param', 'another_another_param'): [1, 2]}),
    ]
)
def test_get_listed_vars(config_data, extracted_list):
    member_level = MemberLevelVars(config_data=config_data)
    assert member_level.get_listed_vars() == extracted_list

def test_no_lists():
    member_level = MemberLevelVars(config_data=config_data_no_lists)
    with pytest.raises(ValueError):
        member_level.ensemble_size()