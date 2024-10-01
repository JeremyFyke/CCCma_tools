from imsi_cli import imsi_logger
from imsi_setup import setup
from imsi_standalone_commands import config, reload, build, submit
from imsi_commands import list, set
import logging
import click
import os
from pathlib import Path

CONTEXT_SETTINGS = dict(help_option_names=["-h", "--help"])


@click.group(invoke_without_command=True, context_settings=CONTEXT_SETTINGS)
@click.option("-f", "--force", is_flag=True, help="Force the command to run")
@click.pass_context
def cli(ctx: click.Context, force: bool) -> None:
    """
    Entry point for imsi CLI.
    """

    is_user_in_setup_dir = Path("./src").exists()
    is_work_dir_env_set = os.getenv("WRK_DIR") is not None
    is_setup_called = ctx.invoked_subcommand == "setup"

    logger = logging.getLogger(__name__)

    if is_work_dir_env_set and not (Path(os.getenv("WRK_DIR")) / "src").exists():
        logger.error(
            f"⚠️  $WRK_DIR = {os.getenv('WRK_DIR')} is not a valid imsi directory. Please check the path and try again."
        )
        exit(1)

    if not any([is_user_in_setup_dir, is_work_dir_env_set, is_setup_called]):
        logger.error(
            "⚠️  src directory not found! This is likely caused by:\n"
            "1. You are not currently in your setup directory or one hasn't been created.\n"
            "    or \n"
            "2. The environment variable WRK_DIR is not set to the correct directory."
        )
        exit(1)

    if is_work_dir_env_set and is_user_in_setup_dir:
        logger.warning(f"\n\n**WARNING**: Both WRK_DIR and src directory found. Defaulting to src at {Path('.').resolve()}\n")

    wrk_dir = Path(os.getenv("WRK_DIR", "."))

    # override with current working directory if in setup dir or setup is called
    if is_user_in_setup_dir or is_setup_called:
        wrk_dir = Path(".")
    
    ctx.ensure_object(dict)
    # These context objects simply store these variables
    # and pass them to downstream click commands
    ctx.obj["force"] = force
    ctx.obj["src"] = wrk_dir / "src"
    ctx.obj["imsi_subtree_src"] = Path("imsi-config") / "imsi-src"
    ctx.obj["imsi_src_path"] = ctx.obj["src"] / ctx.obj["imsi_subtree_src"]

    if ctx.invoked_subcommand != "setup":
        # a separate setup log is created within the setup function.
        logger = imsi_logger.setup_logger(__name__, log_path=wrk_dir)
        logger.info(f"imsi {ctx.invoked_subcommand} invoked")

commands = [setup, config, reload, build, submit, list, set]
for command in commands:
    cli.add_command(command)

if __name__ == "__main__":
    cli()
