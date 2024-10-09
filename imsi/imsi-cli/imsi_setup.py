from imsi_cli import imsi_logger, imsi_init, path_tools
import click
import sys
import tempfile
from pathlib import Path
import functools
import shutil
import os
import logging


def construct_setup_command(**kwargs):
    return " ".join([f"--{k}={v}" for k, v in kwargs.items() if v is not None])


def log_setup_file(setup_path: Path, args: dict):
    logging.basicConfig(
        filename=str(setup_path / ".imsi-setup.log"),
        filemode="a",
        datefmt="%Y-%m-%d %H:%M",
        style="{",
        format="{asctime} - {levelname} - {message}",
        level=logging.DEBUG
    )
    logging.info(f"🚀 IMSI setup for {args['runid']} 🚀")
    setup_args = construct_setup_command(**args)
    logging.info(f"Setup command used: \n\t{shutil.which('imsi')} setup {setup_args}")


@click.command()
@click.option(
    "--runid",
    required=True,
    help='The name of the run to use. Typically a unique short string, not including "_" or special chars.',
)
@click.option(
    "--repo",
    default="git@gitlab.science.gc.ca:CanESM/CanESM5.git",
    help="url or path or repository to clone",
)
@click.option(
    "--ver",
    default=None,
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
    default=None,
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
def setup(
    ctx: click.Context,
    runid: str,
    repo: str,
    ver: str,
    exp: str,
    model: str,
    fetch_method: str,
    seq: str,
    machine: str,
    compiler: str,
    flow: str,
) -> None:
    "See imsi setup --help for more information"
    setup_path = Path(os.getenv("WRK_DIR", runid)).resolve()  # used for logging

    if fetch_method in ["copy", "link"] and ver is not None:
        raise ValueError(
            f"\n\n**ERROR**: When --fetch_method is copy or link, --ver cannot be specified."
        )
    elif fetch_method == "clone" and ver is None:
        raise ValueError(
            f"\n\n**ERROR**: When --fetch_method is clone, --ver must be specified."
        )

    def setup_ui_manager(repo_path: str, fetch_method: str, original_setup_params: dict = None):
        imsi_path = Path(repo_path) / ctx.obj["imsi_subtree_src"]
        sys.path.insert(0, str(Path(imsi_path).resolve()))
        try:
            from imsi.user_interface import ui_manager as uim
        except ModuleNotFoundError:
            msg = f"Could not find imsi module in {imsi_path}. Check that imsi is supported in the provided repo."
            raise ModuleNotFoundError(msg)

        uim.setup_run(
            runid=runid,
            repo=repo_path,
            ver=ver,
            exp=exp,
            model=model,
            fetch_method=fetch_method,
            force=ctx.obj["force"],
            seq=seq,
            machine=machine,
            compiler=compiler,
            flow=flow,
            original_setup_params=original_setup_params,
        )

    if fetch_method == "clone":
        with tempfile.TemporaryDirectory() as tmp_repo_src:
            path_tools.recursive_clone(repo, Path(tmp_repo_src), ver)
            path_tools.check_imsi_src(Path(tmp_repo_src) / ctx.obj["imsi_subtree_src"])
            original_setup_params = {
                "source_repo": repo,
                "fetch_method": fetch_method,
            }
            partial_setup = functools.partial(
                setup_ui_manager,
                repo_path=tmp_repo_src,
                fetch_method="copy",
                original_setup_params=original_setup_params,
            )
            partial_setup()

    elif fetch_method in ["copy", "link"]:
        partial_setup = functools.partial(
            setup_ui_manager,
            repo_path=repo,
            fetch_method=fetch_method,
        )
        partial_setup()

    args = {
        "runid": runid,
        "repo": repo,
        "ver": ver,
        "exp": exp,
        "model": model,
        "fetch_method": fetch_method,
        "seq": seq,
        "machine": machine,
        "compiler": compiler,
        "flow": flow,
    }

    log_setup_file(setup_path, args)
