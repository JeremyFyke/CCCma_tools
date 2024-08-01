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