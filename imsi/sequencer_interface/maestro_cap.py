from imsi.sequencer_interface.sequencers import Sequencer
from imsi.config_manager.config_manager import Configuration

class MaestroSequencerInterface(Sequencer):
    """
    The maestro sequencer cap
    """
    def setup(self, configuration: Configuration):
        """
        Any steps needed to setup the sequencer, including
        cloning source and creating any directories
        """
        sequencing_config = configuration.get_subconfig('sequencing')['parameters']
        maestro_config = sequencing_config.get('sequencer')
        # Annie to fill
        # I suggest here just making a thin interface between Configuration and
        # what needs to happen for maestro. i.e. define downstream functions that take
        # explit args, rather than coupling the actual worker functions to Configuration.


    def config(self, configuration: Configuration):
        """
        Steps needed to configure sequencer files based on updated imsi
        input. Examples might include editing resource files.
        """
        sequencing_config = configuration.get_subconfig('sequencing')['parameters']
        maestro_config = sequencing_config.get('sequencer')
        flow_config = sequencing_config.get('sequencing_flow')
        # Annie to fill

    def submit(self):
        """
        Steps needed to configure sequencer files based on updated imsi
        input. Examples might include editing resource files.
        """         
        # Annie to fill
        raise NotImplementedError("sequencer submit method must be defined")