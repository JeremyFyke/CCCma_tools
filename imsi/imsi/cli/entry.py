"""
imsi CLI
--------

The entry-point console script that interfaces all users commands to imsi.

imsi has several categories of sub-commands. As this module develops further,
the sub-groups are implemented in the relevant downstream modules.
"""

import click
from pathlib import Path
import os
import warnings

from imsi.cli.core_cli import (
    setup,
    config,
    build,
    submit,
    reload,
    set,
    list,
    save_restarts,
)
from imsi.tools.time_manager.timer_cli import chunk_manager
from imsi.tools.ensemble.ensemble_cli import ensemble

CONTEXT_SETTINGS = dict(help_option_names=["-h", "--help"])


def force_dirs(
    path: Path = Path("src"),
):
    user_in_path = path.exists()
    wrk_dir_env_set = os.getenv("WRK_DIR") is not None

    if wrk_dir_env_set and not Path(os.getenv("WRK_DIR"), path).exists():
        raise ValueError(
            f"⚠️  $WRK_DIR = {os.getenv('WRK_DIR')} is not a valid imsi directory. Please check the path and try again."
        )

    if not any([user_in_path, wrk_dir_env_set]):
        raise ValueError(
            f"⚠️  {path} directory not found! This is likely caused by:\n"
            "1. You are not currently in your setup directory or one hasn't been created.\n"
            "    or \n"
            "2. The environment variable WRK_DIR is not set to the correct directory."
        )

    if wrk_dir_env_set and user_in_path:
        warnings.warn(
            f"\n\n**WARNING**: Both WRK_DIR and {path} directory found. Defaulting to CWD {path} at {Path('.').resolve()}\n"
        )


@click.group(
    invoke_without_command=True,
    context_settings=CONTEXT_SETTINGS,
)
@click.option(
    "-f", "--force", is_flag=True, help="Force the operation (for config/reload)"
)
@click.option("--log", is_flag=True, default=True, help="Log the setup command")
@click.pass_context
def cli(ctx, force, log):
    """The Integrated Modelling System Infrastructure (IMSI) is a comprehensive python
    based package used to download, configure, build and run the suite of models in
    the CCCma Integrated Modelling System.

    Append --help to the desired command for usage.

    https://imsi.readthedocs.io/en/latest/readme.html
    """
    ctx.ensure_object(dict)
    ctx.obj["FORCE"] = force
    ctx.obj["LOG"] = log
    ctx.obj["force_dirs"] = force_dirs


# add top-level commands
for command in [setup, config, build, submit, reload, set, list, save_restarts]:
    cli.add_command(command)

# add nested groups
# also add new tools to the entry here
cli.add_command(ensemble)
cli.add_command(chunk_manager)
