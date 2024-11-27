import pytest
from imsi.tools.ensemble.table_utils.data_model import MemberLevelVars
from imsi.tools.ensemble.table_utils.table_model import BroadcastedConfigList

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

config_data_duplicate_runid = {
    "member_level": {
        "ver": "imsi-integration",  # git hash or branch name
        "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
        "fetch_method": "clone",
        "machine": "ppp6",
        "model": "canesm51_p1",
        "runid": ["run1", "run1"],
    }
}

config_data_single_runid_multiple_lists = {
    "member_level": {
        "ver": "imsi-integration",  # git hash or branch name
        "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
        "fetch_method": "clone",
        "machine": "ppp6",
        "model": ["canesm51_p1", "canesm51_p1"],
        "runid": "auto-gen-runid",
    }
}

@pytest.mark.parametrize("config_data, expected", [
    (config_data_one, None),
    (config_data_duplicate_runid, ValueError),
    (config_data_single_runid_multiple_lists, ["auto-gen-runid-0", "auto-gen-runid-1"]),
])
def test_init_broadcasted_config_list(config_data, expected):
    if expected == ValueError:
        with pytest.raises(expected):
            member_level = MemberLevelVars(config_data=config_data["member_level"])
            BroadcastedConfigList(member_level=member_level)
    elif isinstance(expected, list):
        member_level = MemberLevelVars(config_data=config_data["member_level"])
        with pytest.warns():
            broadcasted_config_list = BroadcastedConfigList(member_level=member_level)
            assert broadcasted_config_list.member_level.config_data["runid"] == expected
    else:
        member_level = MemberLevelVars(config_data=config_data["member_level"])
        BroadcastedConfigList(member_level=member_level)

def test_set_nested_value():
    member_level = MemberLevelVars(config_data=config_data_one["member_level"])
    broadcasted_config_list = BroadcastedConfigList(member_level=member_level)
    data = {"a": {"b": {"c": 1}}}
    keys = ("a", "b", "c")
    value = 2
    broadcasted_config_list._set_nested_value(data, keys, value)
    assert data["a"]["b"]["c"] == value