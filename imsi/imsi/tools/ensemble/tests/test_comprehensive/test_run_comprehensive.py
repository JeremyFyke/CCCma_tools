from click.testing import CliRunner

import glob
from imsi.tools.ensemble.ensemble_cli import ensemble

config_files_to_test = glob.glob("config*.yaml")
runner = CliRunner()

for config_file in config_files_to_test:
    result = runner.invoke(ensemble, ["--config-path", config_file, "setup"])
    assert result.exit_code == 0
    result = runner.invoke(ensemble, ["--config-path", config_file, "config"])
    assert result.exit_code == 0
    result = runner.invoke(ensemble, ["--config-path", config_file, "save-restarts"])
    assert result.exit_code == 0
