import os
from pathlib import Path
import click
from imsi_cli import imsi_logger
from imsi_setup import setup
from imsi_commands import list, set, config, reload, build, submit

logger = imsi_logger.setup_logger(__name__)

@click.group(invoke_without_command=True)
@click.option("--force", is_flag=True, help="Force the operation to proceed without confirmation.")
@click.option("--imsi_src", default="CCCma_tools/imsi", help="That path within the repo to the imsi code.")
@click.pass_context
def cli(ctx: click.Context, force: bool, imsi_src: str) -> None:
    """
    Entry point for the IMSI CLI. The CLI is mostly a wrapper for the UIM.
    """
    wrk_dir = Path(os.getenv("WRK_DIR", "."))
    repo_src = wrk_dir / "src"
    imsi_src_path = repo_src / imsi_src

    if ctx.invoked_subcommand != "setup" and not repo_src.exists():
        logger.error(
            "⚠️ `src` directory not found! This is likely caused by:\n"
            "1. You are not currently in your setup directory or one hasn't been created.\n"
            "2. The environment variable WRK_DIR is not set to the correct directory."
        )
        exit(1)

    ctx.ensure_object(dict)
    ctx.obj.update({
        "src": repo_src,
        "imsi_run_src": imsi_src_path,
        "imsi_subtree_src": Path(imsi_src),
        "force": force,
    })

commands = [setup, config, reload, build, submit, list, set]
for command in commands:
    cli.add_command(command)

if __name__ == "__main__":
    cli()
