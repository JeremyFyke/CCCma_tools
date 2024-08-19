from imsi_cli import imsi_logger, path_tools
from typing import Tuple
import pathlib
import sys
import functools
import sys
import click

logger = imsi_logger.setup_logger(__name__)

def with_uim(func):
    @click.pass_context
    @functools.wraps(func)
    def wrapper(ctx, *args, **kwargs):

        sys.path.insert(0, str(ctx.obj["imsi_src_path"].resolve()))
        try:
            from imsi.user_interface import ui_manager as uim
        except ModuleNotFoundError:
            logger.error(f"IMSI not found at {str(ctx.obj['imsi_src_path'].resolve())}. Are you sure IMSI is provided in your repo?")

        return func(ctx, uim, *args, **kwargs)
    return wrapper


def setup_runid_path(runid: str):
    logger.info(f"Checking if {runid} already exists.")
    path_tools.check_runid(runid)
    try:
        pathlib.Path(runid).mkdir()
    except FileExistsError:
        logger.warning(f"The directory {runid} already exists.")
        path_tools.delete_or_abort(runid)

    
    logger.info(f"IMSI setup for {runid}.")
    logger.info(f"{sys.argv}")


def setup_repo(repo: str, model_src_dir: str, ver, fetch_method: str) -> None:
    clone_funcs = {
        "clone": path_tools.clone_repo,
        "link": path_tools.link_repo,
        "copy": path_tools.copy_repo,
    }

    try:
        clone_funcs[fetch_method](repo, model_src_dir, ver)
    except KeyError:
        logger.exception(
            f"Invalid fetch method {fetch_method}. Must be one of clone, link, or copy."
        )


def check_imsi_src(model_imsi_dir: pathlib.Path) -> None:
    if not model_imsi_dir.exists():
        logger.error(f"IMSI directory not found in {model_imsi_dir}")
        exit(1)


def tmp_local_setup(
    repo: str,
    ver: str,
    tmp_repo_path: pathlib.Path,
    imsi_src: pathlib.Path,
):
    
    path_tools.recursive_clone(repo, tmp_repo_path, ver)
    check_imsi_src(tmp_repo_path / imsi_src)

    return tmp_repo_path / imsi_src
