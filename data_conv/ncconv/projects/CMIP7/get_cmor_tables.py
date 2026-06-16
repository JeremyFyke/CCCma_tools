#!/usr/bin/env python
'''
Download CMOR tables from external repo. Log their version & chksums.

Usage example:
    ./get_cmor_tables.py CMIP7 DR-1.2.2.3-v1.0.5
'''

import argparse
import hashlib
import json
import os
import subprocess
import shutil
import sys
from collections import OrderedDict

LOG_FILENAME = 'cmor_tables_version_log.json'

def file_chksums(cmor_tables_dir, skip=None):
    files = sorted(os.listdir(cmor_tables_dir))
    if isinstance(skip, list):
        files = [s for s in files if s not in skip]
    # Compute chksums
    chksums = OrderedDict({})
    for filename in files:
        with open(os.path.join(cmor_tables_dir, filename), 'r') as f:
            w = f.read()
        chksum = hashlib.md5(w.encode()).hexdigest()
        # This should give same result as md5sum, for example:
        # bash-5.1$ md5sum CMIP7_ocnBgchem.json
        # b435b8501315aa261be3b36b62b16ecf  CMIP7_ocnBgchem.json
        chksums[filename] = chksum
    return chksums

def parse_args():
    ''' Parse command line arguments'''
    descrip = '''Get CMOR tables at specified version and write version logfile'''
    parser = argparse.ArgumentParser(description=descrip, formatter_class=argparse.RawDescriptionHelpFormatter)

    # Required arguments
    parser.add_argument('project', type=str,
                        help='project, example: "CMIP7"')
    parser.add_argument('version', type=str,
                        help='version of CMOR tables repo (tag, commit, or "latest")')

    # Optional arguments
    parser.add_argument('-c', '--clobber', action='store_true', default=False,
                        help='if cmor-tables-{version} dir exists, overwrite files in it')
    parser.add_argument('-d', '--delete_tmp_dir', action='store_true', default=False,
                        help='delete tmp dir when done')
    tmp_dir_default = '.tmp_cmor_tables'
    parser.add_argument('--tmp_dir', type=str, default=tmp_dir_default,
                        help=f'tmp dir to clone CMOR tables repo into, default: {tmp_dir_default}')
    return parser.parse_args()


if __name__ == '__main__':

    args = parse_args()
    project = args.project
    version = args.version

    if version.lower() == 'latest':
        # This means checkout the tables repo at whatever is the latest commit on the default main branch.
        # The version string will be set to the commit hash for this, below.
        version = None

    # Specify source of CMOR tables to clone, by project
    config_repo = {
        'CMIP7': {
            'URL': 'https://github.com/WCRP-CMIP/cmip7-cmor-tables',
            'repo': 'git@github.com:WCRP-CMIP/cmip7-cmor-tables.git',
            'tables dir': 'tables',
            'CV file': 'tables-cvs/cmor-cvs.json'
        }
    }
    if project in config_repo:
        repo = config_repo[project]['repo']
        tables_dir = config_repo[project]['tables dir']
        cv_file = config_repo[project]['CV file']
    else:
        raise ValueError(f'Unknown project: {project}')

    if project == 'CMIP7':
        if version and version < 'DR-1.2.2.3-v1.0.0':
            cv_file = 'test/CMIP7-CV_for-cmor.json'

    # Clone CMOR tables repo
    tmp_dir = args.tmp_dir
    if os.path.exists(tmp_dir):
        print(f'CMOR tables repo dir already exists: {tmp_dir}')
        if not os.path.exists(os.path.join(tmp_dir, '.git')):
            raise Exception(f'{tmp_dir} already exists but is not a git repo')
        # If the repo already exists, it may not be in sync with the latest on the remote.
        # Prompt user to check if they want to update the local clone.
        # (Equivalently, the user could delete the local clone and re-run this script to re-clone it.)
        response = input(f'Update the repo in {tmp_dir}? (y for yes, anything else for no) ')
        if response.lower() == 'y':
            cwd = os.getcwd()
            os.chdir(tmp_dir)
            os.system(f'git fetch')
            os.system(f'git pull')
            os.system(f'git checkout main')
            os.chdir(cwd)
    else:
        os.system(f'git clone {repo} {tmp_dir}')

    if version:
        # Check out desired version
        cwd = os.getcwd()
        os.chdir(tmp_dir)
        os.system(f'git checkout {version}')
        os.chdir(cwd)

    # Find out what commit the repo is at
    cwd = os.getcwd()
    os.chdir(tmp_dir)
    out = subprocess.run('git rev-parse --short HEAD'.split(), capture_output=True, text=True)
    commit = out.stdout.strip()
    # Find out if this is a tagged version
    out = subprocess.run(f'git tag --points-at {commit}'.split(), capture_output=True, text=True)
    tag = out.stdout.strip()
    if tag == '':
        tag = None
    print(f'CMOR tables repo commit & tag: {commit}, {tag}')
    os.chdir(cwd)
    print()

    if version:
        # Check if we got the desired version, abort if not
        if (version == commit) or (version == tag):
            print(f'Desired version was checked out: {version}')
        else:
            print(f'Could not checkout desired version: {version}\nAborting CMOR tables update')
            sys.exit()
    else:
        # If version was not specified as a commit or tag, it was version='latest'.
        # The version string is used to label the output dir Set it here to the latest commmit hash.
        version = commit

    # Set dir to which CMOR tables will be copied
    cmor_tables_dir = f'cmor-tables_{version}'
    if os.path.exists(cmor_tables_dir):
        if not args.clobber:
            print(f'Not overwriting existing dir: {cmor_tables_dir}')
            sys.exit()
    else:
        os.makedirs(cmor_tables_dir)

    # Copy tables
    repo_tables_dir = os.path.join(tmp_dir, tables_dir)
    ld = os.listdir(repo_tables_dir)
    for filename in ld:
        shutil.copy(os.path.join(repo_tables_dir,filename), os.path.join(cmor_tables_dir,filename))
    # Copy CV file
    ncconv_cv_filename = f'{project}_CV.json'  # filename that ncconv expects for CVs info
    shutil.copy(os.path.join(tmp_dir, cv_file), os.path.join(cmor_tables_dir, ncconv_cv_filename))

    print(f'Wrote CMOR tables in {cmor_tables_dir}')

    # Compute CMOR table chksums
    chksums = file_chksums(cmor_tables_dir, skip=[LOG_FILENAME])

    # Write log file
    out = OrderedDict({
        'project': project,
        'version': version,
        'config repo': config_repo[project],
        'chksums': chksums
    })
    outfile = os.path.join(cmor_tables_dir, LOG_FILENAME)
    with open(outfile, 'w') as f:
        json.dump(out, f, indent=4)
        print(f'Wrote CMOR tables version log: {outfile}')

    if args.delete_tmp_dir:
        # Remove tmp dir
        shutil.rmtree(tmp_dir)
        print(f'{tmp_dir} deleted')
    else:
        # Remind user the tmp dir isn't needed any more
        print(f'{tmp_dir} can be deleted')
