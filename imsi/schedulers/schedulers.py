import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Dict, Optional

# TODO:
# - deal with submission prefix
#        if "submit_prefix" in self.sim.machine_config['batch_commands'].keys():
#            self.submission_command =  self.sim.machine_config['batch_commands']["submit_prefix"] + " " + self.submission_command


@dataclass
class Scheduler(ABC):
    ''' Defines an abstract interface for scheduler classes '''
    directive_prefix: str
    submission_command: str
    queue_info_command: str
    cancel_command: str
    output_redirect: str
    nominal_directives: List[str] = field(default_factory=list)
    account: Optional[str] = None
    queue: Optional[str] = None

    @abstractmethod
    def set_resource_directives(self, resources: Dict[str, str]):
        '''Sets resource directives based on the provided resources dictionary'''
        pass

    @abstractmethod
    def construct_job_header(self) -> str:
        '''Constructs the job header based on resource directives'''
        pass

    @abstractmethod
    def submit(self, job_script: str) -> str:
        '''Submits a job and returns the job ID'''
        pass

    @abstractmethod
    def query_queue(self) -> str:
        '''Queries the job queue and returns the queue status'''
        pass

    @abstractmethod
    def cancel_job(self, job_id: str) -> str:
        '''Cancels a job given its job ID'''
        pass

    def _run_command(self, command: List[str]) -> str:
        '''Helper method to run a command and return its output'''
        result = subprocess.run(command, capture_output=True, text=True)
        result.check_returncode()
        return result.stdout.strip()

    def construct_job_script(self, user_script: str) -> str:
        '''Constructs the entire job script from the header and user script'''
        job_header = self.construct_job_header()
        return f"{job_header}\n\n{user_script}\n"

@dataclass
class PBSScheduler(Scheduler):
    directive_prefix: str = '#PBS'
    submission_command: str = 'qsub'
    queue_info_command: str = 'qstat'
    cancel_command: str = 'qdel'
    output_redirect: str = '>'
    nominal_directives: List[str] = field(default_factory=list)
    account: Optional[str] = None
    queue: Optional[str] = None

    def set_resource_directives(self, resources: Dict[str, str]):
        self.nominal_directives = [f"{self.directive_prefix} -l {key}={value}" for key, value in resources.items()]
        if self.account:
            self.nominal_directives.append(f"{self.directive_prefix} -A {self.account}")
        if self.queue:
            self.nominal_directives.append(f"{self.directive_prefix} -q {self.queue}")

    def construct_job_header(self) -> str:
        return "\n".join(self.nominal_directives)

    def submit(self, job_script: str) -> str:
        command = [self.submission_command, job_script]
        output = self._run_command(command)
        job_id = output.split('.')[0]  # Extract the job ID
        return job_id

    def query_queue(self) -> str:
        command = [self.queue_info_command]
        return self._run_command(command)

    def cancel_job(self, job_id: str) -> str:
        command = [self.cancel_command, job_id]
        return self._run_command(command)

@dataclass
class SLURMScheduler(Scheduler):
    directive_prefix: str = '#SBATCH'
    submission_command: str = 'sbatch'
    queue_info_command: str = 'squeue'
    cancel_command: str = 'scancel'
    output_redirect: str = '>'
    nominal_directives: List[str] = field(default_factory=list)
    account: Optional[str] = None
    queue: Optional[str] = None

    def set_resource_directives(self, resources: Dict[str, str]):
        self.nominal_directives = [f"{self.directive_prefix} --{key}={value}" for key, value in resources.items()]
        if self.account:
            self.nominal_directives.append(f"{self.directive_prefix} --account={self.account}")
        if self.queue:
            self.nominal_directives.append(f"{self.directive_prefix} --partition={self.queue}")

    def construct_job_header(self) -> str:
        return "\n".join(self.nominal_directives)

    def submit(self, job_script: str) -> str:
        command = [self.submission_command, job_script]
        output = self._run_command(command)
        job_id = output.split()[-1]  # Extract the job ID
        return job_id

    def query_queue(self) -> str:
        command = [self.queue_info_command]
        return self._run_command(command)

    def cancel_job(self, job_id: str) -> str:
        command = [self.cancel_command, job_id]
        return self._run_command(command)

def create_scheduler(scheduler_name: str, account: Optional[str] = None, queue: Optional[str] = None) -> Scheduler:
    '''Factory method to create a scheduler instance based on the scheduler name'''
    if scheduler_name.lower() == 'pbs':
        return PBSScheduler(account=account, queue=queue)
    elif scheduler_name.lower() == 'slurm':
        return SLURMScheduler(account=account, queue=queue)
    else:
        raise ValueError(f"Unknown scheduler name: {scheduler_name}")


# Example usage
def main():
    user_script_content = "echo 'Hello, World!'"
    
    pbs_scheduler = PBSScheduler(account='my_account', queue='my_queue')
    pbs_scheduler.set_resource_directives({'nodes': '1', 'walltime': '01:00:00'})
    job_script_content = pbs_scheduler.construct_job_script(user_script_content)
    
    with open('my_job_script.pbs', 'w') as file:
        file.write(job_script_content)

    print("PBS Job Script:")
    print(job_script_content)
    
    job_id = pbs_scheduler.submit('my_job_script.pbs')
    print(f"PBS Job ID: {job_id}")

    queue_status = pbs_scheduler.query_queue()
    print("PBS Queue Status:")
    print(queue_status)

    cancel_output = pbs_scheduler.cancel_job(job_id)
    print("PBS Cancel Output:")
    print(cancel_output)

    slurm_scheduler = SLURMScheduler(account='my_account', queue='my_partition')
    slurm_scheduler.set_resource_directives({'nodes': '1', 'time': '01:00:00'})
    job_script_content = slurm_scheduler.construct_job_script(user_script_content)
    
    with open('my_job_script.slurm', 'w') as file:
        file.write(job_script_content)

    print("SLURM Job Script:")
    print(job_script_content)
    
    job_id = slurm_scheduler.submit('my_job_script.slurm')
    print(f"SLURM Job ID: {job_id}")

    queue_status = slurm_scheduler.query_queue()
    print("SLURM Queue Status:")
    print(queue_status)

    cancel_output = slurm_scheduler.cancel_job(job_id)
    print("SLURM Cancel Output:")
    print(cancel_output)

if __name__ == "__main__":
    main()
