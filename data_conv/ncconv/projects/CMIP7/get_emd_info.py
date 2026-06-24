#!/usr/bin/env python
'''
Download Essential Model Documentation (EMD) info needed for CMIP7 CMORization from external repo.

Usage example:
    ./get_emd_info.py latest
'''

import argparse
import json
import os
import subprocess
import shutil
import sys
import yaml
from collections import OrderedDict

LOG_FILENAME = 'emd_version_log.json'

def parse_args():
    ''' Parse command line arguments'''
    descrip = '''Get CMOR tables at specified version and write version logfile'''
    parser = argparse.ArgumentParser(description=descrip, formatter_class=argparse.RawDescriptionHelpFormatter)

    # Optional arguments
    emd_files_default = 'emd_files.yaml'
    parser.add_argument('--emd-files', type=str, default=emd_files_default,
                        help=f'specifies EMD content to get, default: {emd_files_default}')
    parser.add_argument('--version', type=str,
                        help='version of EMD repo (tag, commit), defaults to latest')
    parser.add_argument('-c', '--clobber', action='store_true', default=False,
                        help='if emd-{version} dir exists, overwrite files in it')
    parser.add_argument('-d', '--delete_tmp_dir', action='store_true', default=False,
                        help='delete tmp dir when done')
    tmp_dir_default = '.tmp_emd'
    parser.add_argument('--tmp_dir', type=str, default=tmp_dir_default,
                        help=f'tmp dir to clone EMD repo into, default: {tmp_dir_default}')
    return parser.parse_args()


if __name__ == '__main__':

    args = parse_args()
    version = args.version
    project = 'EMD'
    with open(args.emd_files) as f:
        get_files = yaml.safe_load(f)

    # Specify source of CMOR tables to clone, by project
    config_repo = {
        'EMD': {
            'URL': 'https://github.com/WCRP-CMIP/Essential-Model-Documentation',
            'repo': 'git@github.com:WCRP-CMIP/Essential-Model-Documentation.git',
            'branch': 'src-data'
        }
    }
    if project in config_repo:
        repo = config_repo[project]['repo']
        branch = config_repo[project]['branch']
    else:
        raise ValueError(f'Unknown project: {project}')

    # Clone repo
    tmp_dir = args.tmp_dir
    if os.path.exists(tmp_dir):
        print(f'dir already exists: {tmp_dir}')
        if not os.path.exists(os.path.join(tmp_dir, '.git')):
            raise Exception(f'{tmp_dir} already exists but is not a git repo')
    else:
        os.system(f'git clone {repo} {tmp_dir}')

    # Check out branch
    cwd = os.getcwd()
    os.chdir(tmp_dir)
    os.system(f'git checkout {branch}')
    if version:
        # Particular commit was specified (unlikely for EMD, probably we want the latest)
        os.system(f'git checkout {version}')
    os.chdir(cwd)

    # Find out what commit the repo is at
    cwd = os.getcwd()
    os.chdir(tmp_dir)
    out = subprocess.run('git rev-parse --short HEAD'.split(), capture_output=True, text=True)
    commit = out.stdout.strip()
    os.chdir(cwd)
    # The version string is used to label the output dir Set it here to the latest commmit hash.
    version = commit

    # Set dir to which EMD files will be copied
    emd_dir = f'emd_info_{version}'
    if os.path.exists(emd_dir):
        if not args.clobber:
            print(f'Not overwriting existing dir: {emd_dir}')
            sys.exit()
    else:
        os.makedirs(emd_dir)

    # Copy files
    ext = '.json'
    for dir_name, file_list in get_files.items():
        for filename in file_list:
            src_file = os.path.join(tmp_dir, dir_name, filename + ext)
            if not os.path.exists(src_file):
                print(f'{src_file} not found, skipping')
                continue
            destn_dir = os.path.join(emd_dir, dir_name)
            if not os.path.exists(destn_dir):
                os.mkdir(destn_dir)
            shutil.copy(src_file, os.path.join(destn_dir, filename + ext))
            print(f'retrieved {filename}')

    print(f'Wrote EMD info to {emd_dir}')

    # Write log file
    out = OrderedDict({
        'project': project,
        'version': version,
        'config repo': config_repo[project],
    })
    outfile = os.path.join(emd_dir, LOG_FILENAME)
    with open(outfile, 'w') as f:
        json.dump(out, f, indent=4)
        print(f'Wrote EMD version log: {outfile}')

    if args.delete_tmp_dir:
        # Remove tmp dir
        shutil.rmtree(tmp_dir)
        print(f'{tmp_dir} deleted')
    else:
        # Remind user the tmp dir isn't needed any more
        print(f'{tmp_dir} can be deleted')
