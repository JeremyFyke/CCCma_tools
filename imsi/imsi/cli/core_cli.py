import click
import logging
from imsi.user_interface import ui_manager as uim
from pathlib import Path
import shutil
from imsi.cli.validators import SetupOptions, InvalidSetupConfig
from pydantic import ValidationError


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
        level=logging.DEBUG
    )
    
    logging.info(f"🚀 IMSI setup for {args['runid']} 🚀")
    setup_args = construct_setup_command(**args)
    logging.info(f"Setup command used: \n\t{shutil.which('imsi')} setup {setup_args}")



@click.command(help='Setup the run directory and clone source code')
@click.option('--runid', default=None, required=True, help='Unique short string, without "_" or special chars.')
@click.option('--repo', default='git@gitlab.com:cccma/canesm.git', required=True, help='Git repository URL or file path.')
@click.option('--ver', default=None, help='Version of the code to clone.')
@click.option('--exp', default='cmip6-piControl', help='Experiment name.')
@click.option('--model', default=None, help='Optional model run.')
@click.option('--fetch_method', default="clone", help='Specify "clone", "link", or "copy".')
@click.option('--seq', default=None, help='Sequencer to use, like "iss" or "maestro".')
@click.option('--machine', default=None, help='Machine to use.')
@click.option('--flow', default=None, help='Workflow to use.')
@click.pass_context
def setup(ctx, **kwargs):
    try:
        # Validate and instantiate SetupOptions
        config = SetupOptions(**kwargs)
    except InvalidSetupConfig as e:
        click.echo(e)
        return

    # Run the setup with validated config
    uim.setup_run(
        runid=config.runid,
        repo=config.repo,
        ver=config.ver,
        exp=config.exp,
        model=config.model,
        fetch_method=config.fetch_method,
        seq=config.seq,
        machine=config.machine,
        flow=config.flow,
        force=ctx.obj['FORCE']
    )

    if ctx.obj['LOG']:
        log_setup_file(Path(config.runid).resolve(), config.model_dump())


@click.command(help='Configure a simulation with updated settings.')
@click.pass_context
def config(ctx):
    uim.update_config_from_json(force=ctx.obj['FORCE'])
    click.echo("IMSI Config")


@click.command(help='Reload the imsi configuration from the on-disk repo jsons and update the simulation configuration')
@click.pass_context
def reload(ctx):
    uim.reload_config_from_source(force=ctx.obj['FORCE'])
    click.echo("IMSI Update")


@click.command(help='Set an imsi selection in the simulation configuration')
@click.option('-f', '--file', help="Name of a JSON file containing imsi selections.")
@click.option('-s', '--selections', metavar="KEY=VALUE", multiple=True, help="A series of KEY=VALUE selection pairs.")
@click.option('-o', '--options', metavar="KEY=VALUE", multiple=True, help="A series of KEY=VALUE option pairs.")
@click.pass_context
def set(ctx, file, selections, options):
    if any([file, selections, options]):
        uim.set_selections(file, selections, options, force=ctx.obj['FORCE'])
    else:
        click.echo("Error: Must provide at least one of --file, --selections, or --options", err=True)


@click.command(help='List available configuration selections')
@click.option('-r', '--repo', default=None, help='Model code directory.')
@click.option('-e', '--experiments', is_flag=True, help='List supported experiment names.')
@click.option('-m', '--models', is_flag=True, help='List supported model names.')
@click.option('-p', '--platforms', is_flag=True, help='List supported machine names.')
@click.option('-c', '--compilers', is_flag=True, help='List supported compiler names for this machine.')
@click.option('-o', '--options', is_flag=True, help='Available model options.')
def list(repo, experiments, models, platforms, compilers, options):
    if not any([experiments, models, platforms, compilers, options]):
        click.echo("Error: You must select at least one category to list.", err=True)
    else:
        uim.list_choices(repo, experiments, models, platforms, compilers, options)

@click.command(help='Build a simulation')
def build():
    click.echo("IMSI Build")
    uim.compile_model_execs()

@click.command(help='Submit a simulation to run')
def submit():
    click.echo("IMSI submit")
    uim.submit_run()
