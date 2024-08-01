import shutil
import subprocess

from imsi.config_manager.config_manager import Configuration
from imsi.sequencer_interface.sequencers import Sequencer

class MaestroSequencerInterface(Sequencer):
    """
    The maestro sequencer cap
    """

    def setup(self, configuration: Configuration, entry_module='canesm'):
        """
        Any steps needed to setup the sequencer, including
        cloning source and creating any directories
        """
        # Note: this setup function currently mimics most of the
        # functionality and function structure of the CanESM system
        # setup-maestro script in CCCma_tools/maestro-suite/default-config-canesm

        # check early for maestro depedency
        pgm = _get_exec_fullpath('makelinks')

        runid = configuration.get_unique_key_value('runid')
        sequencing_config = configuration.get_subconfig('sequencing')['parameters']
        maestro_config = sequencing_config.get('sequencer')

        # TODO: exp_flow should be resolved in imsi so that
        # model_config and base_flow are no longer required to get
        # the right subset for the requested experiment setup
        model_config = configuration.get_unique_key_value('model_config')
        base_flow = configuration.get_unique_key_value('base_flow')

        dst = maestro_config['SEQ_EXP_HOME']     # destination for setup
        exp_flow = maestro_config['baseflows'][model_config][base_flow]
        maestro_src = exp_flow['maestro_defaults_src']
        modules = exp_flow['flow_definitions'].keys()     # folder names

        if os.path.exists(dst):
            shutil.rmtree(dst)
        else:
            os.makedirs(dst)

        if entry_module not in modules:
            raise ValueError(f'entry_module {entry_module} must be in modules list')

        # initialize folder structure
        init_maestro_experiment_folders(
            dst, modules=modules, entry_module=entry_module
            )

        # create module folders and link
        src_modules = os.path.join(maestro_src, 'modules')    # defaults
        dst_modules = os.path.join(dst, 'modules')
        create_maestro_modules_from_src(src_modules, dst_modules)

        # symlink defaults folder
        os.symlink(os.path.join(maestro_src, "defaults"), os.path.join(dst, "defaults"))

        shutil.copy2(os.path.join(maestro_src, 'experiment.cfg'), dst)

        # setup links to machines using the makelinks maestro tool using
        # the makelinks utility (unless specified, uses
        # ~/.suites/.default_links)
        # makelinks requires:
        #   - the running location to be SEQ_EXP_HOME -> cwd
        #   - SEQ_EXP_HOME to be set as an env variable -> env
        # TODO the makelinks tool isn't overly complicated; in the future
        # it might desirable to remove this dependency in favour of
        # having the same functionality implemented here.

        maestro_env = None
        if 'SEQ_EXP_HOME' not in os.environ:
            # this is a weak check (could be set but empty/DNE)
            maestro_env = os.environ.copy()
            maestro_env['SEQ_EXP_HOME'] = dst

        cmd = [pgm, '-f', f'--experiment={runid}']

        try:
            proc = subprocess.run(cmd, cwd=dst, env=maestro_env, capture_output=True)
            proc.check_returncode()
        except subprocess.CalledProcessError as e:
            raise Exception("Failed call: '{cmd}': {err}".format(cmd=' '.join(proc.args), err=proc.stderr))

    def config(self, configuration: Configuration):
        """
        Steps needed to configure sequencer files based on updated imsi
        input. Examples might include editing resource files.
        """
        sequencing_config = configuration.get_subconfig('sequencing')['parameters']
        maestro_config = sequencing_config.get('sequencer')
        flow_config = sequencing_config.get('sequencing_flow')

    def submit(self):
        """
        Steps needed to configure sequencer files based on updated imsi
        input. Examples might include editing resource files.
        """
        raise NotImplementedError("sequencer submit method must be defined")
def init_maestro_experiment_folders(path: str, entry_module: str = 'module', modules: list[str] = None):
    """Initialize the experiment folder structure as required by maestro.

    The modules folders must contain at least one subfolder named
    entry_module.

    Parameters
        path: Path to where to initialize the maestro sequencing directory
        entry_module: name of entry module required by maestro (linked
            to maestro "EntryModule"). Required.
        modules: list of names of modules (subfolder). If None, will only
            include the entry_module.

    References
    [1] https://wiki.cmc.ec.gc.ca/wiki/Maestro_Files_and_Folders
    """
    if modules is None:
        modules = [entry_module]

    if not entry_module in modules:
        raise ValueError('entry_module must match one of modules provided')

    # required by maestro
    folders = ['modules', 'resources', 'hub', 'listings', 'logs', 'sequencing']

    for f in folders:
        os.makedirs(os.path.join(path, f))
    for m in modules:
        os.makedirs(os.path.join(path, 'modules', m))

    # this is a relative symlink
    os.symlink(os.path.join('modules', entry_module), os.path.join(path, "EntryModule"))

def create_maestro_modules_from_src(src: str, dst: str):
    """Create maestro module structure from src/modules
    (default/templates) to dst/modules
    """

    if not os.path.basename(os.path.normpath(dst)) == 'modules':
        raise ValueError("dst path must be a folder named 'modules' for maestro")

    # all files (recursive)
    src_files = [p for p in glob.glob(os.path.join(src, "**"), recursive=True) if os.path.isfile(p)]

    # only include folders that are subfolders of src and immediate
    # subfolders, ie. do not include src, src/module1, src/module2, etc.
    allfolders = glob.glob(os.path.join(src, '*/**/'), recursive=True)

    # use normpath before dirname to account for potential trailing os.sep
    # TODO a pathlib.Path solution would be cleaner:
    # [f.relative_to(src) for f in Path(src).rglob(".") if not f.samefile(src) and not f.parent.samefile(src)]
    src_rel_folders = [os.path.relpath(f, src) for f in allfolders if os.path.dirname(os.path.normpath(f)) != src]

    # create local dirs within modules
    for f in src_rel_folders:
        dst_folder = os.path.join(dst, f)
        if os.path.exists(dst_folder):
            shutil.rmtree(f)
        os.makedirs(dst_folder)

    # link in version controlled files
    for f in src_files:
        s = os.path.relpath(f, src)
        os.symlink(f, os.path.join(dst, s))

def _get_exec_fullpath(program_name):
    """Return full path to program"""
    pgm = shutil.which(program_name)
    if pgm is None:
        raise FileNotFoundError(
            f"No program '{program_name}' found. For using the maestro "
            "sequencer, maestro-related tools must be available "
            "on your system."
            )
    return pgm
