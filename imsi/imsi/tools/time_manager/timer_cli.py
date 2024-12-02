
import click
import sys
from imsi.tools.time_manager.chunk_manager import (
    get_current_chunk,
    increment_chunk_logic,
    init_tracking_file,
    write_env_variables_to_file,
)
import json


@click.group()
def chunk_manager():
    """Manage time information for simulation chunks."""
    pass

@chunk_manager.command()
@click.option('--chunk-file', required=True, type=click.Path(exists=True), help="Path to the chunks file.")
@click.option('--tracking-file', default="tracking.json", help="Path to the tracking file.")
@click.option('--timer-name', required=True, help="The name of the timer to track the chunking session.")
def current(chunk_file, tracking_file, timer_name):
    """Get the current chunk for a specific timer from the chunk_file."""
    chunk_data = get_current_chunk(tracking_file, timer_name)
    if chunk_data is not None:
        print(json.dumps(chunk_data, indent=2))
    else:
        click.echo(f"Error: Timer '{timer_name}' not found in tracking file.", err=True)
        sys.exit(1)

@chunk_manager.command()
@click.option('--chunk-file', required=True, type=click.Path(exists=True), help="Path to the chunks file.")
@click.option('--tracking-file', default="tracking.json", help="Path to the tracking file.")
@click.option('--timer-name', required=True, help="The name of the timer to track the chunking session.")
def increment(chunk_file, tracking_file, timer_name):
    """Move to the next time chunk for a given timer and update the tracking file."""
    status = increment_chunk_logic(chunk_file, tracking_file, timer_name)
    click.echo(status)

@chunk_manager.command()
@click.option('--chunk-file', required=True, type=click.Path(exists=True), help="Path to the chunks file.")
@click.option('--tracking-file', default="tracking.json", help="Path to the tracking file.")
@click.option('--timer-name', required=True, help="The name of the timer to track the chunking session.")
def init(chunk_file, tracking_file, timer_name):
    """Initialize the tracking file with the first chunk for the specified timer."""
    init_tracking_file(chunk_file, tracking_file, timer_name)

@chunk_manager.command()
@click.option('--chunk-file', required=True, type=click.Path(exists=True), help="Path to the chunks file.")
@click.option('--tracking-file', default="tracking.json", help="Path to the tracking file.")
@click.option('--timer-name', required=True, help="The name of the timer to track the chunking session.")
@click.option('--prefix', required=True, help="Prefix for environment variables.")
@click.option('--output-file', required=True, type=click.Path(), help="Path to the output shell file.")
@click.option('--calendar', default="noleap", help="Calendar system for cftime (e.g., 'gregorian', 'noleap', '360_day').")
def shell_timer_file(chunk_file, tracking_file, timer_name, prefix, output_file, calendar):
    """Create a shell file with environment variables based on the current chunk data."""
    
    # Get the current chunk data
    chunk_data = get_current_chunk(tracking_file, timer_name)
    if chunk_data is None:
        click.echo(f"Error: Timer '{timer_name}' not found in tracking file.", err=True)
        sys.exit(1)

    # Extract relevant dates from the current chunk
    restart_date = chunk_data["RESTART"]
    start_date = chunk_data["START"]
    stop_date = chunk_data["END"]

    # Call the function to write the environment variables to a file
    write_env_variables_to_file(restart_date, start_date, stop_date, prefix, output_file, calendar)
    click.echo(f"Environment variables written to {output_file}.")
