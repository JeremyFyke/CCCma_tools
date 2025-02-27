import click

from imsi.tools.disk_tools.disk_tools import clean_run

@click.command(help="Cleans up directories after a run. "
               "By default cleans up temp and stored data, but can remove any combonation of temp data, stored data, and setup directory")
@click.option(
    "--runid_path",
    default=None,
    required=True,
    help='Directory where the run has been created. Must contain imsi config file for the run',
)
@click.option("-s", "--setup", is_flag=True, help="Set flag if you want to clean setup directory")
@click.option("-t", "--temp", is_flag=True, help="Set flag if you want to clean temp data")
@click.option("-d", "--data", is_flag=True, help="Set flag if you want to clean stored data")
def clean(runid_path, setup, temp, data):
    # If no options selected by default cleans data and temp directories
    if not temp and not setup and not data:
        temp = True
        data = True
    clean_run(runid_path, setup, temp, data)
