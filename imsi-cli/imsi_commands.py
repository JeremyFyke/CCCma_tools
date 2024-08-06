from imsi_cli import imsi_logger
from imsi_cli.imsi_init import pipx_run
import click

logger = imsi_logger.setup_logger(__name__)

@click.command("list", context_settings=dict(ignore_unknown_options=True, allow_extra_args=True,))
@pipx_run("list")
def list(ctx: click.Context):
    """List available configuration selections"""
    pass  # The actual command execution is handled by the decorator

@click.command("set", context_settings=dict(ignore_unknown_options=True, allow_extra_args=True,))
@pipx_run("set")
def set(ctx: click.Context):
    """Set an imsi selection in the simulation configuration"""
    pass

@click.command("build", context_settings=dict(ignore_unknown_options=True, allow_extra_args=True,))
@pipx_run("build")
def build(ctx: click.Context):
    """Build a simulation
    """
    pass  # The actual command execution is handled by the decorator

@click.command("config", context_settings=dict(ignore_unknown_options=True, allow_extra_args=True,))
@pipx_run("config")
def config(ctx: click.Context):
    """Configure a simulation, using updated settings from the imsi_configuration_${runid}.json file"""
    pass  # The actual command execution is handled by the decorator

@click.command("reload", context_settings=dict(ignore_unknown_options=True, allow_extra_args=True,))
@pipx_run("reload")
def reload(ctx: click.Context):
    """Reload the imsi configuration from the on-disk repo jsons and update the simulation configuration"""
    pass  # The actual command execution is handled by the decorator

@click.command("submit", context_settings=dict(ignore_unknown_options=True, allow_extra_args=True,))
@pipx_run("submit")
def submit(ctx: click.Context):
    """
    Submit a simulation to run
    """
    pass  # The actual command execution is handled by the decorator
