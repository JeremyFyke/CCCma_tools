import click


# Define the ensemble sub-group
@click.group(help="Commands to manage ensemble runs")
def ensemble():
    """Manage ensemble runs."""
    pass

# Add subcommands under ensemble
@ensemble.command(help="Build ensemble configurations")
@click.option('--config', required=True, help="Path to the ensemble configuration file.")
def build(config):
    click.echo(f"Building ensemble with configuration from {config}")
    # Ensemble build logic here...

@ensemble.command(help="Submit ensemble jobs")
@click.option('--batch-size', default=10, help="Number of jobs to submit per batch.")
def submit(batch_size):
    click.echo(f"Submitting ensemble jobs in batches of {batch_size}")
    # Ensemble submit logic here...