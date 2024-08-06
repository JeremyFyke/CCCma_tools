from imsi_cli import imsi_logger, path_tools
import pathlib
import subprocess
import functools
import click
import time

logger = imsi_logger.setup_logger(__name__)

def pipx_run(command: str) -> None:
    """
    Custom decorator to run a pipx command.
    
    Args:
        command (str): The IMSI command to run.
    """
    def decorator(func):
        @functools.wraps(func)
        @click.pass_context
        def wrapper(ctx: click.Context, *args, **kwargs):
            args_to_str = " ".join(ctx.args)
            cmd = f"pipx run --spec {ctx.obj['imsi_run_src']} -- imsi-src-cli {command} {args_to_str}"
            logger.debug(f"⚡ Running command: {cmd}")
            subprocess.run(cmd, shell=True, check=True)
            return func(ctx, *args, **kwargs)
        return wrapper
    return decorator

def check_imsi_src(model_imsi_dir: pathlib.Path) -> None:
    if not model_imsi_dir.exists():
        logger.exception(f"IMSI directory not found in {model_imsi_dir}")

def tmp_local_setup(
    repo: str,
    ver: str,
    tmp_repo_path: pathlib.Path,
    imsi_src: pathlib.Path,
):
    # time this!
    logger.info("🕒 Cloning temp imsi code base...")
    start = time.time()

    path_tools.recursive_clone(repo, tmp_repo_path, ver)
    end = time.time()
    logger.info(f"🕒 Cloning the temp imsi code base took {end - start:.2f} seconds.")

    check_imsi_src(tmp_repo_path / imsi_src)
    logger.info(f"🎉 Successsfully cloned an imsi-compatible code base!")

    return tmp_repo_path / imsi_src
