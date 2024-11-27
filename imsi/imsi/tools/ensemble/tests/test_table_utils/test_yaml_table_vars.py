from pathlib import Path
import pytest
from imsi.tools.ensemble.table_utils.table_model import (
    YAMLTableVars,
    BroadcastedConfigList,
)
from imsi.tools.ensemble.table_utils.data_model import MemberLevelVars
import warnings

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
        "model": ["canesm51_p1", "canesm51_p1"],
    }
}

config_table_example = {
    "runid": "run-yaml-002",
    "exp": "cmip6-historical",
    "merged_model_experiment": None,
    "components": {"CanAM": {"namelists": {"canam_settings": {"ppm_rdm_num_pert": 2}}}},
}

config_table_example_same_key_diff_value = {
    "runid": "run-yaml-005",
    "exp": "cmip6-historical",
    "merged_model_experiment": None,
    "components": {
        "CanAM": {"namelists": {"canam_settings": {"ppm_rdm_num_pert": 14}}}
    },
}

config_table_example_diff_key = {
    "runid": "run-yaml-005",
    "exp": "cmip6-historical",
    "merged_model_experiment": None,
    "components": {"CanAM": {"namelists": {"banana": {"ppm_rdm_num_pert": 14}}}},
}

unique_runids = [{"runid": "run-yaml-002"}, {"runid": "run-yaml-005"}]
non_unique_runids = [{"runid": "run-yaml-002"}, {"runid": "run-yaml-002"}]


def test_get_keys():
    member_level = MemberLevelVars(config_data=config_data_one["member_level"])
    yaml_table_vars = YAMLTableVars(
        member_level=member_level,
        config_table=Path("tests/test_table_utils/config_table.yaml"),
    )
    assert BroadcastedConfigList.get_keys(config_table_example) == {
        "components",
        "runid",
        "components:CanAM",
        "exp",
        "merged_model_experiment",
        "components:CanAM:namelists:canam_settings:ppm_rdm_num_pert",
        "components:CanAM:namelists:canam_settings",
        "components:CanAM:namelists",
    }


@pytest.mark.parametrize(
    "config_table_list,expected",
    [
        ([config_table_example, config_table_example_same_key_diff_value], None),
        ([config_table_example, config_table_example_diff_key], UserWarning),
    ],
)
def test_check_identical_keys_in_dicts(config_table_list, expected):
    member_level = MemberLevelVars(config_data=config_data_one["member_level"])
    yaml_table_vars = YAMLTableVars(
        member_level=member_level,
        config_table=Path("tests/test_table_utils/config_table.yaml"),
    )

    if expected is None:
        BroadcastedConfigList.check_identical_keys_in_dicts(config_table_list)

    elif expected == UserWarning:
        with pytest.warns(expected):
            BroadcastedConfigList.check_identical_keys_in_dicts(config_table_list)


@pytest.mark.parametrize(
    "config_table_list,expected",
    [
        (unique_runids, None),
        (non_unique_runids, ValueError),
    ],
)
def test_check_unique_runids(config_table_list, expected):
    member_level = MemberLevelVars(config_data=config_data_one["member_level"])
    yaml_table_vars = YAMLTableVars(
        member_level=member_level,
        config_table=Path("tests/test_table_utils/config_table.yaml"),
    )

    if expected is None:
        yaml_table_vars.check_runids_not_identical(config_table_list)

    elif expected == ValueError:
        with pytest.raises(expected):
            yaml_table_vars.check_runids_not_identical(config_table_list)


@pytest.mark.parametrize(
    "config_data,expected",
    [
        (unique_runids, UserWarning),
    ],
)
def test_add_member_levels_keys(config_data, expected):
    member_level = MemberLevelVars(config_data=config_data_two["member_level"])
    yaml_table_vars = YAMLTableVars(
        member_level=member_level,
    )
    if expected:
        with pytest.warns(expected):
            yaml_table_vars.add_member_level_keys(config_data)
            import logging

            logging.info(yaml_table_vars.add_member_level_keys(config_data))
    else:
        yaml_table_vars.add_member_level_keys(config_data)


@pytest.mark.parametrize(
    "config_data, expected",
    [
        (
            config_data_one,
            [
                {
                    "runid": "run-yaml-001",
                    "exp": "cmip6-piControl",
                    "merged_model_experiment": None,
                    "components": {
                        "CanAM": {
                            "namelists": {"canam_settings": {"ppm_rdm_num_pert": 2}}
                        }
                    },
                    "fetch_method": "clone",
                    "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
                    "ver": "imsi-integration",
                    "machine": "ppp6",
                    "model": "canesm51_p1",
                },
                {
                    "runid": "run-yaml-002",
                    "exp": "cmip6-historical",
                    "merged_model_experiment": None,
                    "components": {
                        "CanAM": {
                            "namelists": {"canam_settings": {"ppm_rdm_num_pert": 2}}
                        }
                    },
                    "fetch_method": "clone",
                    "repo": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
                    "ver": "imsi-integration",
                    "machine": "ppp6",
                    "model": "canesm51_p1",
                },
            ],
        )
    ],
)
def test_get_table(config_data, expected):

    # with pytest.raises(UserWarning):
    member_level = MemberLevelVars(config_data=config_data["member_level"])

    yaml_table_vars = YAMLTableVars(
        member_level=member_level,
        config_table=Path(
            "tests/test_table_utils/config_table_identical_keypaths.yaml"
        ),
    )
    with pytest.warns(UserWarning, match="List found in member_level config"):
        assert yaml_table_vars.get_table() == expected
