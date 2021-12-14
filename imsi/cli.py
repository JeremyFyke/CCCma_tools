"""Console script for imsi."""
import argparse
import sys
import os
import os.path
import subprocess
from imsi import imsi_main

def main():
    """Console script for imsi."""
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest='command')
    
    setup = subparsers.add_parser('setup', help='Setup rundirectory and clone source code')
    setup.add_argument('--runid', required=True, help='The name of the run to use')
    setup.add_argument('--repo', default='git@gitlab.com:cccma/canesm.git', help='url or path or repository to clone')
    setup.add_argument('--ver', default='develop_canesm', help='Version of the code to clone (commit, branch, tag...')
    setup.add_argument('--exp', default='cmip6-piControl', help='The experiment to run, contained under experiments directory in CanESM/CONFIG')
    setup.add_argument('--model', required=True, default='', help='Optional. The model run, contained under model in CanESM/CONFIG. Can be changed later.')
    setup.add_argument('--fetch_method', default='clone', help='Optionally specify "link" or "copy" to softlink or copy the code from disk instead of cloning')

    config = subparsers.add_parser('config', help='Configure a simulation')
    config = subparsers.add_parser('build', help='Build a simulation')
    config = subparsers.add_parser('submit', help='Submit a simulation to run')

    args = parser.parse_args()

    if args.command == 'setup':
        if (args.fetch_method == 'clone'):
            print(f'Cloning {args.ver} from {args.repo} for {args.runid}')
        elif (args.fetch_method == 'link'):
            print(f'Soft linking source from {args.repo} for {args.runid}')    
        elif (args.fetch_method == 'copy'):
                print(f'Copying source from {args.repo} for {args.runid}')    
        else:
            raise ValueError('--fetch_methods must be one of "clone", "link" or "copy"')

        imsi_main.setup_run(args.runid, args.repo, args.ver, args.exp, args.model, args.fetch_method)
    
    if args.command == 'config':
        imsi_main.config_run()
        print("IMSI Config")

    if args.command == 'build':
        print("IMSI Build")
        imsi_main.build_run()        

    if args.command == 'submit':
        print("IMSI submit")
        imsi_main.submit_run()  

if __name__ == "__main__":
    sys.exit(main())  # pragma: no cover
