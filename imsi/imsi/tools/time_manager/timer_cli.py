
import click
import sys
from imsi.tools.time_manager.chunk_manager import (
    get_current_chunk,
    increment_chunk_logic,
    init_tracking_file,
    date_strings_to_cftime,
    date_start_duration_to_cftime,
    segment_chunk_size_to_cftime,
    write_env_variables_to_file,
    check_if_first_chunk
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
@click.option('--tracking-file', default="tracking.json", help="Path to the tracking file that contains the current time information for the simulation.")
@click.option('--timer-name', required=True, help="The name of the timer to track the chunking session.")
@click.option('--prefix', required=True, help="Prefix for environment variables.")
@click.option('--output-file', required=True, type=click.Path(), help="Path to the output shell file.")
@click.option('--calendar', default="noleap", help="Calendar system for cftime (e.g., 'gregorian', 'noleap', '360_day').")
def shell_timer_file_from_tracker(tracking_file, timer_name, prefix, output_file, calendar):
    """
    Create a shell file with environment variables based on the current chunk data.
    The tracking file contains only the current date/time information for the simulation,
    usually named something like ".simulation.time.state", ie. start, stop, and restart times
    for the current segment.
    """
    
    # Get the current chunk data
    chunk_data = get_current_chunk(tracking_file, timer_name)
    if chunk_data is None:
        click.echo(f"Error: Timer '{timer_name}' not found in tracking file.", err=True)
        sys.exit(1)

    # Extract relevant dates from the current chunk
    restart_date = chunk_data["RESTART"]
    start_date = chunk_data["START"]
    stop_date = chunk_data["END"]

    # Convert strings into cftime objects
    restart_date_cf, start_date_cf, stop_date_cf = date_strings_to_cftime(restart_date, start_date, stop_date, calendar)

    # Call the function to write the environment variables to a file
    write_env_variables_to_file(restart_date_cf, start_date_cf, stop_date_cf, prefix, output_file)
    click.echo(f"Environment variables written to {output_file}.")

@chunk_manager.command()
@click.option('--isostr', type=str, required=True, help="Date string in iso8601 format representing the start date of a simulation segment")  
@click.option('--chunk-delta', type=str, required=True, help="Duration string in iso8601 format")
@click.option('--prefix', required=True, help="Prefix for environment variables.")
@click.option('--output-file', required=True, type=click.Path(), help="Path to the output shell file.")
@click.option('--calendar', default="noleap", help="Calendar system for cftime (e.g., 'gregorian', 'noleap', '360_day').")
def shell_timer_file_from_iso8601(isostr, chunk_delta, prefix, output_file, calendar):
    """Create a shell file with environment variables based on the current chunk data."""

    restart_date, start_date, stop_date = date_start_duration_to_cftime(isostr, chunk_delta, calendar)

    # Call the function to write the environment variables to a file
    write_env_variables_to_file(restart_date, start_date, stop_date, prefix, output_file)
    click.echo(f"Environment variables written to {output_file}.")

@chunk_manager.command()
@click.option('--start-time', required=True, type=str, help="Date string in iso8601 format representing the start date of a simulation segment")
@click.option('--stop-time', required=True, type=str, help="Date string in iso8601 format represent the stop date of a simulation segment")
@click.option('--chunk-size', required=True, type=str, help="Duration string in iso8601 format representing the size of a simulation segment")
@click.option('--loop-index', required=True, type=int, help="Integer value representing the index of a simulation segment")
@click.option('--prefix', required=True, help="Prefix for environment variables.")
@click.option('--output-file', required=True, type=click.Path(), help="Path to the output shell file.")
@click.option('--calendar', default="noleap", help="Calendar system for cftime (e.g., 'gregorian', 'noleap', '360_day').")
def shell_timer_file_from_index(start_time, stop_time, chunk_size, loop_index, prefix, output_file, calendar):
    """
    Create a shell file with environment variables based on start/stop dates, chunk size, and loop index

    Primarily used for Maestro sequencer.
    """

    restart_date, start_date, stop_date = segment_chunk_size_to_cftime(start_time, stop_time, chunk_size, loop_index, calendar)

    # Call the function to write the environment variables to a file
    write_env_variables_to_file(restart_date, start_date, stop_date, prefix, output_file)
    click.echo(f"Environment variables written to {output_file}.")

@chunk_manager.command()
@click.option('--chunk-file', required=True, type=click.Path(exists=True), help="Path to the chunks file.")
@click.option('--tracking-file', default="tracking.json", help="Path to the tracking file.")
@click.option('--timer-name', required=True, help="The name of the timer to track the chunking session.")
def is_first_chunk(chunk_file, tracking_file, timer_name):
    # boolean is cast to int
    click.echo(int(check_if_first_chunk(timer_name, chunk_file, tracking_file)))
