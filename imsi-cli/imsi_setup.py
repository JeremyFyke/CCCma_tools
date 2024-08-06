from imsi_cli import imsi_logger, imsi_init
import click
import subprocess
import tempfile
from pathlib import Path
logger = imsi_logger.setup_logger(__name__)

@click.command(context_settings=dict(
    ignore_unknown_options=True,
    allow_extra_args=True,
))
@click.option(
    "--repo",
    default="git@gitlab.com:cccma/canesm.git",
    help="url or path or repository to clone",
)
@click.option(
    "--imsi_submodule",
    default=None,
    help="url or path or repository to clone for submodule containing the tools",
)
@click.option(
    "--ver",
    default="develop_canesm",
    help="Version of the code to clone (commit, branch, tag...",
)
@click.pass_context
def setup(ctx: click.Context, repo: str, imsi_submodule: str,  ver: str) -> None:
    "See imsi setup --help for more information"

    with tempfile.TemporaryDirectory() as tmp_repo_src:
        tmp_repo_src_path = Path(tmp_repo_src)

        tmp_imsi_path = imsi_init.tmp_local_setup(
            imsi_submodule or repo, # fancy!
            ver, tmp_repo_src_path, 
            "imsi" if imsi_submodule else ctx.obj["imsi_subtree_src"]
        )

        args_str = f"{' '.join(ctx.args)} --repo={repo} --ver={ver}"
        logger.info(f"⚡ Running imsi setup with the following arguments: {args_str}")

        subprocess.run(
            f"pipx run --no-cache --spec {tmp_imsi_path} -- imsi-src-cli setup {args_str}",
            shell=True
        )
