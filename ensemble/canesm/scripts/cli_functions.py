from typing import Union
import click
import subprocess
import os
import sys
import yaml
import shutil
from git import Repo
import uuid


@click.command()
@click.option('--submit', is_flag=True, show_default=True, default=False,
              help='start the simulations running after setup')
@click.option('--extend', default=None, type=int,
              help='Extend the ensemble by n years. If an integer the simulation is extended by years, if a string of'
                   'the format YYYY_mMM then the simulation is extended by YYYY years and MM months')
@click.argument('config_file')
def setup_ensemble(config_file: str, submit: bool, extend: Union[int, str]):
    """
    Setup an ensemble run with the parameters in CONFIG_FILE
    """

    ens = get_ensemble(config_file)

    if submit:
        ens.submit_ensemble = submit

    if extend:
        ens.extend_ensemble(extend)
    else:
        ens.setup_ensemble()
        ens.copy_config_to_remote()


@click.command()
@click.argument('config_file')
@click.option('-n', '--num_jobs', default=None, type=int,
              help='Only submit the next n jobs of the ensemble. If not provided all'
                   'jobs will be submitted')
@click.option('--show_status', is_flag=True, default=False,
              help='Show the current submission status of the ensemble and exit')
@click.option('--delay', default=0,
              help='Number of minutes to delay the submission of each job')
def submit_ensemble(config_file, num_jobs, show_status, delay):
    """
    Submit the next NUM_JOBS ensemble members. If NUM_JOBS is not provided all members
    will be submitted
    """

    ens = get_ensemble(config_file)
    if show_status:
        ens.db.show_table()
        return
    else:
        for job in get_submitter(config_file, delay, num_jobs):
            job.submit()


@click.command()
@click.argument('config_file')
def monitor_ensemble(config_file):
    """
    Monitor an ensemble run using setup parameters determined from CONFIG_FILE
    """

    monitor_file = os.path.join(os.path.dirname(os.path.realpath(__file__)), '..', 'ensemble_monitor')
    subprocess.run('bokeh serve ' + monitor_file + ' --args ' + str(os.path.abspath(config_file)), shell=True)


def setup_code(ver):
    # clone the CanESM code into a temporary folder
    temp_folder = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                               'cloned_code',
                                               str(uuid.uuid4())))
    canesm_folder = os.path.join(temp_folder, 'CanESM')
    os.makedirs(canesm_folder, exist_ok=True)

    canesm5 = Repo.clone_from(url='git@gitlab.science.gc.ca:CanESM/CanESM5.git', to_path=canesm_folder)
    canesm5.git.checkout(ver)
    canesm5.git.submodule('init', 'CCCma_tools')
    canesm5.git.submodule('update', 'CCCma_tools')

    ensemble_folder = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                                   'cccma_tools',
                                                   canesm5.submodule('CCCma_tools').hexsha))

    # move the bit we need and get rid of the rest
    if not os.path.isdir(ensemble_folder):
        try:
            shutil.copytree(os.path.join(canesm_folder, 'CCCma_tools', 'ensemble'), ensemble_folder)
        except FileNotFoundError:
            ensemble_folder = os.path.abspath(os.path.join(ensemble_folder, '..', 'default'))
            # raise FileNotFoundError('This version of CanESM does not include the ensemble setup package')
    shutil.rmtree(temp_folder)

    return ensemble_folder


def get_ensemble(config_file):
    opt = yaml.load(open(config_file, 'r'), Loader=yaml.SafeLoader)
    ver = opt['ver']

    folder = setup_code(ver)
    sys.path.append(folder)

    from canesm import CanESMensemble

    return CanESMensemble.from_config_file(config_file)


def get_submitter(config_file, delay=None, num_jobs=None):
    opt = yaml.load(open(config_file, 'r'), Loader=yaml.SafeLoader)
    ver = opt['ver']

    folder = setup_code(ver)
    sys.path.append(folder)

    from canesm import CanESMensemble
    from canesm.job_submitter import CanESMsubmitter

    ens = CanESMensemble.from_config_file(config_file)

    return CanESMsubmitter(ens.db, delay=delay, num_jobs=num_jobs)
