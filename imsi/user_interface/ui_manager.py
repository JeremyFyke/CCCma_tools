from imsi.config_manager import config_manager as cm
from imsi.shell_interface import shell_interface_manager 
import os, shutil, sys

def setup_run(runid, repo, ver, exp, model, fetch_method, seq, machine=None, compiler=None):
    ''' 
    Create a run directory, clone in the source code, and checkout version ver  
    
    Inputs:
    -------
    runid : str
        The name of the simulation, also used to create the directory.
    repo : str
        The path or url to the git repository to be cloned.
    ver : str
        The git treeish to checkout, typically a commit, tag or branch name
    exp : str
        Name of a valid imsi experiment to setup (required)
    model : str
        Name of a valid imsi model to use (optional)
    fetch_method: str
        How to get the source. Either "clone", "copy" or "link".
    seq : str
        Sequencer to use. Currently either "iss" or "maestro"

    Outputs:
    --------
    Returns nothing, but creates the directory named for runid and recursively
    clones the code from repo and afterwards checks out ver.
    '''
    # Moving forward, there will need to be more configurable set of paths
    # or options for where to put things. These might be in the user config
    # or machine config, or elsewhere.
    # In terms of dealing with cloning or not, having different paths might help to
    # separate the source from the working directory.   
    if os.path.exists(runid):
        print(f'\n\n**WARNING**: The directory {runid} already exists.')
        delete_or_abort(runid)
    os.mkdir(runid)
    os.chdir(runid) 

    # Write the setup log:
    with open(".imsi-setup.log", "a") as f:
        datestr = get_date_string()
        f.write(f"IMSI setup for {runid} on {datestr}\n\n")
        f.write(' '.join(sys.argv))
        f.write("\n---\n\n") 

    cwd = os.getcwd()

    # Clone, soft link or copy the source code
    # ** name 'canesm' is hard used for sourcedir, but could/should be relaxed? (source?)
    #    imsi should not really be specific to canesm**
    if fetch_method == 'clone':
        print(f'Cloning {ver} from {repo} for {runid}')
        git_tools.recursive_clone(repo, "canesm", ver)
    elif fetch_method == 'link':
        print(f'Soft linking source from {repo} for {runid}')
        os.symlink(repo, "canesm")
    elif fetch_method == 'copy':
        print(f'Copying source from {repo} for {runid}')
        shutil.copytree(repo, "./canesm", symlinks=True, ignore_dangling_symlinks=True)  

    src_dir = os.path.join(cwd, "canesm")
    imsi_config_path = os.path.join(src_dir, 'imsi-config') # Requirement that imsi-config appears at the highest repo level of a supported model repo.
    if not os.path.exists(imsi_config_path):
        raise ValueError("\n\n **ERROR**: 'imsi-config' directory not found at the top repo level, but is required. Is this a valid imsi configured code base?")

    os.chdir(cwd)

    setup_params = {
       "runid" : runid,
       "work_dir" : cwd,         # implicitly set by user
       "source_path" : src_dir,  # Make settable in upstream imsi (machine) config? and/or at cmd line?
       "source_repo" :  repo,  # about tracking, but not so used
       "source_version" : ver, # "
       "run_config_path" : os.path.join(cwd, 'config'), # convention. Make settable?
       "imsi_config_path" : imsi_config_path            # convention. Make settable?
    }

    # create a DB / cm 
    db = cm.JsonConfigDatabase(imsi_config_path)
    config_manager = cm.ConfigManager(db)
                                                        # perhaps these should be recast as a user_inputs dict or such  
    configuration = config_manager.create_configuration(model_name=model,       # user input
                                                        experiment_name=exp,    # user input
                                                        machine_name=machine,   # user input - optional
                                                        compiler_name=compiler, # user input - optional
                                                        setup_params=setup_params)
    shell_interface_manager.build_config_dir(db, configuration)

    print(f"\nIMSI setup complete. You can now: \n\n\t\t cd {runid} \n")


