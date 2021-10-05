"""Console script for imsi."""
import argparse
import sys
import os
import os.path
import subprocess
import imsi

def setup_run(runid, repo, ver, exp, model):
    '''Create a run directory, clone in the source code, and checkout version ver
    
    Inputs:
    -------
    runid : str
        The name of the simulation, also used to create the directory.
    repo : str
        The path or url to the git repository to be cloned.
    ver : str
        The git treeish to checkout, typically a commit, tag or branch name 

    Outputs:
    --------
    Returns nothing, but creates the directory named for runid and recursively
    clones the code from repo and afterwards checks out ver.
    '''
    if os.path.exists(runid):  
        raise NameError(f'The directory {runid} already exists')
    os.mkdir(runid)
    os.chdir(runid)
    cwd = os.getcwd()
    gitout = subprocess.run(["git", "clone", "--recursive", repo, 'canesm'])
    os.chdir('canesm')
    canesm_src_dir = os.getcwd()
    gitout = subprocess.run(["git", "checkout", ver])
    gitout = subprocess.run(["git", "submodule", "update", "--recursive", "--init", "--checkout"]) 
    os.chdir(cwd)
    os.mkdir('config')
    os.chdir('config')
    imsi_config_path = os.path.join(canesm_src_dir, 'CONFIG/imsi-config')
    sim = imsi.Simulation(imsi_config_path, exp, model)
    sim.setup()

def main():
    """Console script for imsi."""
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest='command')
    
    setup = subparsers.add_parser('setup', help='Setup rundirectory and clone source code')
    setup.add_argument('--runid', help='The name of the run to use')
    setup.add_argument('--repo', default='git@gitlab.com:cccma/canesm.git', help='url or path or repository to clone')
    setup.add_argument('--ver', default='develop_canesm', help='Version of the code to clone (commit, branch, tag...')
    setup.add_argument('--exp', default='cmip6-piControl', help='The experiment to run, contained under experiments directory in CanESM/CONFIG')
    setup.add_argument('--model', default='', help='Optional. The model run, contained under model in CanESM/CONFIG. Can be changed later.')


    config = subparsers.add_parser('config', help='Configure a simulation')

    args = parser.parse_args()

    if args.command == 'setup':
        print(f'Cloning {args.ver} from {args.repo} for {args.runid}')
        setup_run(args.runid, args.repo, args.ver, args.exp, args.model)
    
    if args.command == 'config':
        print("Configuring the model ala makejob")



if __name__ == "__main__":
    sys.exit(main())  # pragma: no cover
