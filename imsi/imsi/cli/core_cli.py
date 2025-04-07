import imsi
from imsi.user_interface.setup_manager import (
    setup_run,
    ValidatedSetupOptions,
    InvalidSetupConfig,
)
import imsi.user_interface.ui_manager as uim
from imsi.utils.general import get_active_venv
from imsi.utils.git_tools import is_repo_clean, git_add_commit
from imsi.cli.core_logging import cli_logger_file

import click
from functools import wraps
import logging
from pathlib import Path
import shutil
import subprocess
import os
import sys
import warnings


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
            f"⚠️  {path} directory not found! Possibly because:\n"
            "1. You are not currently in your setup directory or one hasn't been created.\n"
            "    or \n"
            "2. The environment variable WRK_DIR is not set to the correct directory."
        )

    if wrk_dir_env_set and user_in_path:
        warnings.warn(
            f"\n\n**WARNING**: Both WRK_DIR and {path} directory found. Defaulting to CWD {path} at {Path('.').resolve()}\n"
        )


def construct_setup_command(**kwargs):
    return " ".join([f"--{k}={v}" for k, v in kwargs.items() if v is not None])


def log_setup_file(setup_path: Path, args: dict):
    # Get the root logger and clear any existing handlers
    logger = logging.getLogger()
    if logger.hasHandlers():
        logger.handlers.clear()

    # Reinitialize logging configuration
    logging.basicConfig(
        filename=str(setup_path / ".imsi-setup.log"),
        filemode="a",
        datefmt="%Y-%m-%d %H:%M",
        style="{",
        format="{asctime} - {levelname} - {message}",
        level=logging.DEBUG,
    )

    logging.info(f"🚀 IMSI setup for {args['runid']} 🚀")
    setup_args = construct_setup_command(**args)
    logging.info(f"Setup command used: \n\t{shutil.which('imsi')} setup {setup_args}")


def log_cli(func=None):
    # decorator for logging imsi cli click commands
    def decorator_func(func):
        # the actual decorator
        @wraps(func)
        def wrapper_func(*args, **kwargs):
            # the actual function being wrapped

            track = True
            check_state_on_folders = ['src', 'config']

            # hack - required to make sure that:
            #  - this logging isn't possible for all imsi functions (eg setup)
            #  - logs aren't written to files when imsi cli commands are invoked
            #    from the wrong location
            force_dirs()     # success -> pwd == work dir
            cwd = os.getcwd()

            if args:
                if isinstance(args[0], click.core.Context):
                    # get the cli func name from the context rather than
                    # func.__name__ (because of how click invokes func names)
                    ctx = args[0]
                    func_name = ctx.info_name
            else:
                # FIXME TODO fallback
                func_name = func.__name__

            # imsi metadata
            imsi_meta = f"imsi {imsi.__version__} {imsi.__path__[0]}"
            imsi_venv = get_active_venv()

            # init log
            cli_logger = cli_logger_file(cwd)
            cli_logger.info(f'INVOKING {func_name}')
            cli_logger.info(' '.join(sys.argv))
            cli_logger.info(imsi_meta)
            cli_logger.info(f'VIRTUAL_ENV {imsi_venv}')

            if track:
                # log artefacts
                config_dir = os.path.join(cwd, 'config')
                stfile = 'cli_snapshot_state.sh'
                tracker_script = os.path.join(os.path.dirname(__file__), stfile)

                if not os.path.exists(tracker_script):
                    raise FileNotFoundError(f'ERROR missing snapshot tool: {stfile}')
                try:
                    proc = subprocess.run([tracker_script] + check_state_on_folders, capture_output=True)
                    proc.check_returncode()
                except subprocess.CalledProcessError as e:
                    cli_logger.error(f'state snapshot failed')
                    cli_logger.error(f'HALT {func_name} not run')
                    raise ChildProcessError("Failed call: {cmd}\n{err}".format(cmd=' '.join(proc.args), err=proc.stdout.decode())) from e

                cli_logger.info('IMSI state:{sha1}'.format(sha1=proc.stdout.decode().strip()))

                # force a clean repo for /config
                clean_config, _ = is_repo_clean(config_dir)
                if not clean_config:
                    # always force the config dir to be clean
                    msg = f"IMSI pre-run commit cli:{func_name}"
                    git_add_commit(msg=msg, path=config_dir)
                    cli_logger.info(msg)

            # invoke the wrapped function
            try:
                result = func(*args, **kwargs)
            except Exception as e:
                cli_logger.error(f'ERROR {func_name} {type(e).__name__}')
                raise e
            cli_logger.info(f'COMPLETED {func_name}')
            return result
        return wrapper_func
    if func:
        # hack to handle decorator without kwargs (style)
        return decorator_func(func)
    return decorator_func


@click.command()
@click.option(
    "--runid",
    default=None,
    required=True,
    help='Unique short string, without "_" or special chars.',
)
@click.option(
    "--repo",
    default="git@gitlab.science.gc.ca:CanESM/CanESM5.git",
    required=True,
    help="Git repository URL or file path.",
)
@click.option("--ver", default=None, help="Version of the code to clone.")
@click.option("--exp", default="cmip6-piControl", help="Experiment name.")
@click.option("--model", default=None, help="Optional model run.")
@click.option(
    "--fetch_method", default="clone", help='Specify "clone", "link", or "copy".'
)
@click.option("--seq", default=None, help='Sequencer to use, like "iss" or "maestro".')
@click.option("--machine", default=None, help="Machine to use.")
@click.option("--flow", default=None, help="Workflow to use.")
@click.option("--postproc", default=None, help="Postprocessing profile to use.")
@click.pass_context
def setup(ctx, **kwargs):
    """Create a run directory, obtain the model source code, and extract all required model configuration files.

    https://imsi.readthedocs.io/en/latest/usage.html#setting-up-a-run
    """
    try:
        setup_args = ValidatedSetupOptions(**kwargs)
    except InvalidSetupConfig as e:
        click.echo(e)
        raise e

    setup_run(setup_args, force=ctx.obj["FORCE"])

    if ctx.obj["LOG"]:
        log_setup_file(Path(kwargs["runid"]).resolve(), kwargs)


@click.command(help="Configure a simulation with updated settings.")
@click.pass_context
@log_cli
def config(ctx):
    force_dirs(Path("src"))
    uim.validate_version_reqs()
    uim.update_config_from_json(force=ctx.obj["FORCE"])
    click.echo("IMSI Config")


@click.command(
    help="Reload the imsi configuration from the on-disk repo jsons and update the simulation configuration"
)
@click.pass_context
@log_cli
def reload(ctx):
    force_dirs(Path("src"))
    uim.validate_version_reqs()
    uim.reload_config_from_source(force=ctx.obj["FORCE"])
    click.echo("IMSI Update")


@click.command(help="Set an imsi selection in the simulation configuration")
@click.option("-f", "--file", help="Name of a JSON file containing imsi selections.")
@click.option(
    "-s",
    "--selections",
    metavar="KEY=VALUE",
    multiple=True,
    help="A series of KEY=VALUE selection pairs.",
)
@click.option(
    "-o",
    "--options",
    metavar="KEY=VALUE",
    multiple=True,
    help="A series of KEY=VALUE option pairs.",
)
@click.pass_context
@log_cli
def set(ctx, file, selections, options):
    force_dirs(Path("src"))
    uim.validate_version_reqs()
    if any([file, selections, options]):
        uim.set_selections(file, selections, options, force=ctx.obj["FORCE"])
    else:
        click.echo(
            "Error: Must provide at least one of --file, --selections, or --options",
            err=True,
        )


@click.command(help="List available configuration selections")
@click.option("-r", "--repo", default=None, help="Model code directory.")
@click.option(
    "-e", "--experiments", is_flag=True, help="List supported experiment names."
)
@click.option("-m", "--models", is_flag=True, help="List supported model names.")
@click.option("-p", "--platforms", is_flag=True, help="List supported machine names.")
@click.option(
    "-c",
    "--compilers",
    is_flag=True,
    help="List supported compiler names for this machine.",
)
@click.option("-o", "--options", is_flag=True, help="Available model options.")
@click.pass_context
def list(ctx, repo, experiments, models, platforms, compilers, options):
    if not repo:
        force_dirs(Path("src"))
        uim.validate_version_reqs()
    else:
        uim.validate_version_reqs(Path(repo)/"imsi-config")
    if not any([experiments, models, platforms, compilers, options]):
        click.echo("Error: You must select at least one category to list.", err=True)
    else:
        uim.list_choices(repo, experiments, models, platforms, compilers, options)


@click.command(
    context_settings=dict(ignore_unknown_options=True,),
    add_help_option=False  # Disable automatic help flag
)
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
@log_cli
def build(args):
    force_dirs(Path("src"))
    uim.validate_version_reqs()
    click.echo("IMSI Build")
    uim.compile_model_execs(args)


@click.command(help="Submit a simulation to run")
@log_cli
def submit():
    force_dirs(Path("src"))
    uim.validate_version_reqs()
    click.echo("IMSI submit")
    uim.submit_run()


@click.command(
    context_settings=dict(ignore_unknown_options=True,),
    add_help_option=False  # Disable automatic help flag
)
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
@log_cli
def save_restarts(args):
    force_dirs(Path("src"))
    uim.validate_version_reqs()
    click.echo("IMSI save restarts")
    uim.save_restarts(args)


@click.command(help="Get sequencer status information.")
def status():
    force_dirs(Path("src"))
    uim.validate_version_reqs()
    uim.get_sequencer_status()
