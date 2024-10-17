import hydra
from omegaconf import OmegaConf, DictConfig
from imsi.ensemble.data_model import EnsembleLevelVars, MemberLevelVars, InputConfig
from imsi.ensemble.table_model import TextTableVars, YAMLTableVars, YAMLVars
from imsi.ensemble.setup_ensemble import ensemble_steps


# @hydra.main(version_base=None, config_name="config.yaml", config_path=".")
def main(cfg):
    # load the config from file manually
    # cfg = OmegaConf.load("/home/rna001/DEVELOPMENT/ensemble/CanESM5/CCCma_tools/imsi/imsi/ensemble/config.yaml")

    ensemble_config = InputConfig(
        ensemble_level=EnsembleLevelVars(**cfg.ensemble_level),
        member_level=MemberLevelVars(config_data=cfg.member_level),
    )

    table_class_map = {
        ".txt": TextTableVars(member_level=ensemble_config.member_level, ensemble_level=ensemble_config.ensemble_level),
        ".yaml": YAMLTableVars(member_level=ensemble_config.member_level, config_table=ensemble_config.ensemble_level.config_table),
        None: YAMLVars(member_level=ensemble_config.member_level),
    }

    config_table = ensemble_config.ensemble_level.config_table
    table = table_class_map.get(config_table.suffix if config_table else None)

    if table is None:
        raise ValueError(f"Unsupported file type: {config_table}")

    return ensemble_config, table.get_table()
    # ensemble_steps(ensemble_config, table.get_table())


if __name__ == "__main__":
    main()
