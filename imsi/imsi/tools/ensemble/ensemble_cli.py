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
@click.option(
    "--skip-setup",
    is_flag=True,
    default=True,
    help="Skip the setup step to save time.",
)
@click.pass_context
def ensemble(ctx, config_path, skip_setup):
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
    ctx.obj["skip_setup"] = skip_setup


def execute_with_setup(ctx: click.Context, main_action: callable):
    """
    Helper function to optionally run setup and then execute the main action.
    """
    ensemble_config = ctx.obj["ensemble_config"]
    table = ctx.obj["table"]

    # Perform setup if not skipped
    if not ctx.obj.get("skip_setup", False):
        ensemble_manager.run_setup_and_config(
            ensemble_config=ensemble_config, table=table
        )

    # Execute the main action
    main_action(ensemble_config=ensemble_config, table=table)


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
    execute_with_setup(ctx, ensemble_manager.save_restarts_ensemble)


@ensemble.command(help="Compile the ensemble member directories.")
@click.pass_context
def build(ctx):
    click.echo("Compiling the ensemble member directories.")
    execute_with_setup(ctx, ensemble_manager.compile_ensemble)


@ensemble.command(help="Submit the ensemble jobs.")
@click.pass_context
def submit(ctx):
    click.echo("Submitting the ensemble jobs.")
    execute_with_setup(ctx, ensemble_manager.submit_ensemble)
