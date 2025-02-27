import click
from pathlib import Path

from imsi.tools.disk_tools.disk_tools import clean_run

@click.command(help="clean run directories")
@click.option(
    "--runid_path",
    default=None,
    required=True,
    help='Directory where the run has been created containing ',
)
@click.option("-s", "--setup", is_flag=True, help="Set flag if you want to delete setup directory")
@click.option("-t", "--temp", is_flag=True, help="Set flag if you want to delete temp data")
@click.option("-d", "--data", is_flag=True, help="Set flag if you want to delete stored data")
def clean(runid_path, setup, temp, data):
    
    click.echo("clean up run")
    clean_run(runid_path, setup, temp, data)

