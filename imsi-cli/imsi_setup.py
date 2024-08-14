from imsi_cli import imsi_logger, imsi_init
import click
import sys
import tempfile
from pathlib import Path

logger = imsi_logger.setup_logger(__name__)


@click.command()
@click.option(
    "--runid",
    required=True,
    help='The name of the run to use. Typically a unique short string, not including "_" or special chars.',
)
@click.option(
    "--repo",
    default="git@gitlab.com:cccma/canesm.git",
    help="url or path or repository to clone",
)
@click.option(
    "--imsi_submodule",
    default="git@gitlab.com:cccma/CCCma_tools.git",
    help="url or path or repository to clone for submodule containing imsi. This will help speed things up!",
)
@click.option(
    "--ver",
    default="develop_canesm",
    help="Version of the code to clone (commit, branch, tag...",
)
@click.option(
    "--exp",
    default="cmip6-piControl",
    help="The experiment to run, contained under experiments directory in CanESM/CONFIG",
)
@click.option(
    "--model",
    default=None,
    required=True,
    help="The model run, contained under model in CanESM/CONFIG. Can be changed later.",
)
@click.option(
    "--fetch_method",
    default="clone",
    help='Defaults to "clone". Optionally specify "link" or "copy" to softlink or copy the code from disk instead of cloning',
)
@click.option(
    "--seq",
    default="iss",
    help='Sequencer to use. Valid options are "iss" and "maestro". Defaults to "iss"',
)
@click.option(
    "--machine",
    default=None,
    help="Optionally specify the machine to use. If not specified, infer machine from hostname.",
)
@click.option(
    "--compiler",
    default=None,
    help="Optionally specify the compiler to use. If not specified, infer compiler from machine.",
)
@click.option(
    "--flow",
    default=None,
    help="Sequencing flow to use.",
)
@click.pass_context
def setup(ctx: click.Context, runid: str, repo: str, imsi_submodule: str, ver: str, exp: str, model: str, fetch_method: str, seq: str, machine: str, compiler: str, flow:str) -> None:
    "See imsi setup --help for more information"
    with tempfile.TemporaryDirectory() as tmp_repo_src:
        tmp_imsi_path = imsi_init.tmp_local_setup(
            imsi_submodule or repo, # fancy!
            ver,
            Path(tmp_repo_src), 
            "imsi" if imsi_submodule else ctx.obj["imsi_subtree_src"]
        )

        sys.path.insert(0, str(tmp_imsi_path.resolve()))
        from imsi.user_interface import ui_manager as uim
        uim.setup_run(
            runid=runid,
            repo=repo,
            ver=ver,
            exp=exp,
            model=model,
            fetch_method=fetch_method,
            seq=seq,
            machine=machine,
            compiler=compiler,
            flow=flow
        )
