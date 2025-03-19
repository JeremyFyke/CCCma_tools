import click
from pathlib import Path
from omegaconf import OmegaConf
from imsi.tools.ensemble.config import load_config
from imsi.tools.ensemble import ensemble_manager


@click.group(
    help="Commands to manage ensemble runs", chain=True, invoke_without_command=True
)
@click.option(
    "--config-path",
    required=True,
    default="./config.yaml",
    help="Name of the configuration file.",
)
@click.pass_context
def ensemble(ctx, config_path):
    """Manage ensemble runs."""
    ctx.ensure_object(dict)

    config_path = Path(config_path)

    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    cfg = OmegaConf.load(config_path)
    click.echo(f"Setting up ensemble with configuration: {config_path}")
    ensemble_config, table = load_config(cfg)
    ctx.obj["ensemble_config"] = ensemble_config
    ctx.obj["table"] = table


@ensemble.command(help="Setup an ensemble of configurations")
@click.pass_context
def setup(ctx):
    """Setup an ensemble using a specific Hydra configuration."""
    ensemble_manager.run_setup_and_config(
        ensemble_config=ctx.obj["ensemble_config"], tables=ctx.obj["table"]
    )


@ensemble.command(help="Save the restart files for each ensemble member.")
@click.pass_context
def save_restarts(ctx):
    click.echo("Saving restart files for each ensemble member.")
    ensemble_manager.save_restarts_ensemble(
        ensemble_config=ctx.obj["ensemble_config"], tables=ctx.obj["table"]
    )


@ensemble.command(help="Compile the ensemble member directories.")
@click.pass_context
def build(ctx):
    click.echo("Compiling the ensemble member directories.")
    ensemble_manager.compile_ensemble(
        ensemble_config=ctx.obj["ensemble_config"], tables=ctx.obj["table"]
    )


@ensemble.command(help="Submit the ensemble jobs.")
@click.pass_context
def submit(ctx):
    click.echo("Submitting the ensemble jobs.")
    ensemble_manager.submit_ensemble(
        ensemble_config=ctx.obj["ensemble_config"], tables=ctx.obj["table"]
    )


@ensemble.command(help="Check the status of the ensemble jobs.")
@click.pass_context
def status(ctx):
    click.echo("Checking the status of the ensemble jobs.")
    ensemble_manager.status_ensemble(
        ensemble_config=ctx.obj["ensemble_config"], tables=ctx.obj["table"]
    )
