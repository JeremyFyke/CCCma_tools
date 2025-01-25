from collections import namedtuple
from dataclasses import dataclass, field, asdict
import datetime
from functools import cached_property
import json
import os
import re
import subprocess
import textwrap
from typing import List, Dict, Optional
from functools import cached_property

from imsi.scheduler_interface.schedulers import Scheduler, BatchJob
from imsi.tools.time_manager import chunk_manager as cm
from imsi.tools.time_manager.cftime_utils import parse_iso8601_like
from imsi.utils.general import get_date_string, write_shell_script

ALLOWED_JOB_STATUSES = {
    'queued': 'QUEUED',
    'running': 'RUNNING',
    'success': 'COMPLETED',
    'fail': 'FAILED'
}
ACTIVE_JOB_STATUSES = [
    ALLOWED_JOB_STATUSES['queued'],
    ALLOWED_JOB_STATUSES['running']
]

UNAWARE_DATETIME_FORMAT = "%Y%m%d%H%M%S"
UNAWARE_DATETIME_PATTERN = "(^\d{4})([0-2][0-9])([0-3][0-9])([0-2][0-9])([0-5][0-9])([0-5][0-9])"

JOB_STATUS_FILENAME_TEMPLATE = '{job_name}_{start_time}_{stop_time}.status'

SCRIPT_INTERPRETER_DIRECTIVE = "#!/bin/bash"
SCRIPT_COMMENT_CHAR = "#"

SCRIPT_HEADER_TEMPLATE = """
{interpreter}
# Imsi created shell environment file
# {tool_title} created on date: {date_string}
{header_comments}
{methods}

"""

SCRIPT_IMSI_ENV_COMMAND = """
# method to invoke imsi environment:
with_venv() {
    local venv_path="$1"
    shift
    ( source "$venv_path/bin/activate" && "$@" )
}
"""
# note that this is a raw literal string (prefix r) so that we don't
# have to enter escapes on slashes; and r can still be used with f
# formatted literal string
SCRIPT_BODY_TEMPLATE = r"""
job_name={job_name}
timer_name={timer_name}
timer_tracking_file={timer_tracking_file}
sequencing_dates_file={sequencing_dates_file}
listings_dir={listings_dir}
submit_next={submit_next_bool}
submit_dependents={submit_dependents_bool}
iss_cfg={iss_config_file}
clean_scratch={clean_scratch_bool}

# source required input information regarding env vars, settings and timers.
source {run_config_dir}/computational_environment
source {run_config_dir}/shell_parameters

# Create a scratch directory
IMSI_SCRATCH={sequencing_scratch_dir}/{runid}/{runid}_scratch_{job_name}_${{{timer_name}}}_$$
mkdir -p $IMSI_SCRATCH
cd $IMSI_SCRATCH

# Parse timers for this job, and set appropriate shell variables
with_venv "$IMSI_VENV" imsi chunk-manager shell-timer-file-from-tracker --timer-name $timer_name --tracking-file $timer_tracking_file --output-file {run_config_dir}/job_env_dates_$timer_name --prefix 'job'
source {run_config_dir}/job_env_dates_$timer_name

# Update job status
with_venv "$IMSI_VENV" imsi iss set-status -t RUNNING -j $job_name -s "$job_start_date" -e "$job_stop_date" -o "$listings_dir"

# User defined scripting
return_status=0
source {user_script} || return_status=$?

# check for errors and set status
if (( return_status == 0 )); then
    with_venv "$IMSI_VENV" imsi iss set-status -t COMPLETED -j $job_name -s "$job_start_date" -e "$job_stop_date" -o "$listings_dir"
else
    with_venv "$IMSI_VENV" imsi iss set-status -t FAILED -j $job_name -s "$job_start_date" -e "$job_stop_date" -o "$listings_dir"
    exit 1
fi

#
# wrap
#
cd {work_dir}
if $clean_scratch; then
    rm -rf $IMSI_SCRATCH
fi

#
# job cycling
#

# dependents
if [[ "$submit_dependents" = true ]]; then
    dependent_jobs=$( with_venv "$IMSI_VENV" imsi iss get-job-dependents -j $job_name -c $iss_cfg )
    for dep_job in $dependent_jobs; do
        dep_is_ready=$( with_venv "$IMSI_VENV" imsi iss ready-to-submit -j $dep_job -c $iss_cfg )
        if (( dep_is_ready == 1 )); then

            # get timer info
            d_tn=$( with_venv "$IMSI_VENV" imsi iss get-timer-name -j $dep_job -c $iss_cfg )
            d_timestr=$( with_venv "$IMSI_VENV" imsi iss get-timer-state -n $d_tn -i $timer_tracking_file )
            d_st=$(echo "$d_timestr" | sed -n 's/.*START=\([^,]*\).*/\1/p')
            d_et=$(echo "$d_timestr" | sed -n 's/.*END=\([^,]*\).*/\1/p')

            # submit and update status
            with_venv "$IMSI_VENV" imsi iss submit -j $dep_job -c $iss_cfg
            with_venv "$IMSI_VENV" imsi iss set-status -t QUEUED -j $dep_job -s "$d_st" -e "$d_et" -o "$listings_dir"

        fi
    done
fi

# next iteration

# increment the timer
with_venv "$IMSI_VENV" imsi chunk-manager increment --timer-name $timer_name --tracking-file $timer_tracking_file --chunk-file $sequencing_dates_file

if [[ "$submit_next" = true ]]; then
    job_is_ready=$( with_venv "$IMSI_VENV" imsi iss ready-to-submit -j $job_name -c $iss_cfg )
    if (( job_is_ready == 1 )); then

        # get timer info
        timestr=$( with_venv "$IMSI_VENV" imsi iss get-timer-state -n $timer_name -i $timer_tracking_file )
        st=$(echo "$timestr" | sed -n 's/.*START=\([^,]*\).*/\1/p')
        et=$(echo "$timestr" | sed -n 's/.*END=\([^,]*\).*/\1/p')

        # submit and update status
        with_venv "$IMSI_VENV" imsi iss submit -j $job_name -c $iss_cfg
        with_venv "$IMSI_VENV" imsi iss set-status -t QUEUED -j $job_name -s "$st" -e "$et" -o "$listings_dir"

    fi
fi

"""

SCRIPT_FOOTER = """
"""

def to_shell_bool(boolean : bool):
    if boolean:
        return "true"
    else:
        return "false"

# simple containers
Parent = namedtuple('Parent', ['job_name', 'run_conditional_on'])
Dependent = namedtuple('Dependent', ['job_name', 'run_conditional_on'])

@dataclass
class SSSjob:
    ''' A class to contain an individal job run in the sequencer'''
    # only the ingredients that make the job
    # job status is handled through run-time tooling

    submission_script_fullpath: str   # Name/path of the batch job script
    job_identifier: str               # Job name to be used in queue/listings/scratch dirs
    user_script_to_source: str        # This is an extant shell script that will be sourced within this job.
    directives: list = field(default_factory=list)                  # These are directives for the scheduler, like wallclock, cores, etc
    listings_basename: str ='output'              # Path/prefix name where to place job listings.

    sequencing_dates_file: str = '' # This is a fullpath to the csv file with rows being each job chunk, and columns RETART, START, END (from imsi time manager)
    timer_name: str = ''          # The name of the counter to use for this job in the time tracking file

    submit_next: bool = True                       # if the job should submit the next iteration of the job
    submit_dependents_on_complete: bool = True     # if the job should submit where it is listed in depends_on
    depends_on: Optional[Dict[str, str]] = None  # empty list if not provided

    clean_scratch: bool = True      # Remove the scratch directory if the job completes

def get_job_dependents(jobs: dict, job_name: str):
    """
    an ugly way to construct a relationship 'lookup' by flattening
    the config structure
    returns the information for a SINGLE job_name
    """
    if job_name not in jobs:
        raise KeyError()
    dependents = []
    for job,spec in jobs.items():
        if job == job_name:
            continue
        depends_on = spec.get('depends_on', None)
        if depends_on is not None:
            for dep in depends_on:
                if job_name == dep:
                    transposed_dep = Dependent(job, depends_on.get(job_name))
                    dependents.append(transposed_dep)
    return dependents

def get_job_parents(jobs: dict, job_name: str):
    """get parent job names for a requested job_name"""
    if job_name not in jobs:
        raise KeyError()
    r = jobs[job_name].get('depends_on', None)
    parents = []
    if r:
        for item in r.items():
            parents.append(Parent(*item))
    return parents

class SSSFlow:
    """A simple flow object to help establish relationships between
    SSSjob objects.

    Note: This is not akin to a formal tree/DAG and there is limited
    functionality.
    """

    # Note: it is tempting to define this class as a @dataclass(frozen=True)
    # since we are limited in recreating properoties with setters; however,
    # to do so would complicate setting the generated properties in
    # __post_init__.

    def __init__(self, jobs: List[SSSjob]):
        if isinstance(jobs, SSSjob):
            jobs = [jobs]
        self._jobs = jobs
        self.entry = self._resolve_entry()
        self.job_dependents = self.__get_job_relationship("dependents")
        self.job_parents = self.__get_job_relationship("parents")

    @property
    def jobs(self):
        jobids = [j.job_identifier for j in self._jobs]
        if len(jobids) != len(set(jobids)):
            raise AttributeError("job identifiers must be unique")
        return {job.job_identifier: job for job in self._jobs}

    @jobs.setter
    def jobs(self, val: List[SSSjob]):
        # FUTURE TODO dev if needed -- could do set self._jobs = val
        # and reset all other related props
        raise AttributeError("can't reset jobs once instantiated")

    @cached_property
    def __jobsdict(self):
        # convenience property
        return {job.job_identifier: asdict(job) for job in self.jobs.values()}

    def _resolve_entry(self):
        # validation
        # determine the entry job, ie. the one that doesn't have a `depends_on`
        # (which should 'None' by definition of the SSSjob property)
        assumed_entry = [k.job_identifier for k in self._jobs if k.depends_on == None]
        if len(assumed_entry) == 1:
            # entry is defined
            self._validate_dependencies()
            return assumed_entry[0]
        elif len(self._jobs) == 1:
            # this means there is one job and it also has a depends_on
            raise AttributeError("single job flow cant have 'depends_on' attribute")
        else:
            raise AttributeError("bad flow design; can't have more than one entry job")

    def _validate_dependencies(self):
        # check properties of dependency job names (keys) and conditions (values)
        for name, j in self.__jobsdict.items():
            if j['depends_on']:
                for jn,val in j['depends_on'].items():
                    if jn == name:
                        raise KeyError(f"dependent of job '{name}' cannot be itself")
                    if jn not in self.__jobsdict:
                        raise KeyError(f"job '{name}' cannot depend on non-existent job '{jn}'")
                    if val not in cm.TIME_CHUNK_INDICES:
                        raise ValueError(f"job dependency condition for '{name}' cannot be '{val}'")

    def __get_job_relationship(self, generation):
        # get the relationship between jobs, either the job's 'parents'
        # (upstream) or 'dependents' (downstream)
        if generation == 'parents':
            handler = get_job_parents
        elif generation == 'dependents':
            handler = get_job_dependents
        else:
            raise ValueError(
                f"handler must be one of 'parents' or 'dependents', not '{generation}'"
                )
        m = {}
        for job in self.jobs:
            m[job] = handler(self.__jobsdict, job)
        return m

@dataclass
class SimpleShellSequencer:
    ''' A class to contain the top level information of a sequencer'''
    runid: str 
    run_config_dir: str    
    sequencer_config_dir: str      
    sequencing_scratch_dir: str 
    work_dir: str 
    scheduler: Scheduler              
    scheduler_submission_command: str # e.g. qsub or sbatch
    # All jobs handled by this scheduler.
    jobs: TypingOrderedDict[str, SSSjob] = field(default_factory=OrderedDict)

    def add_job(self, job):
        """Add a job to the jobs OrderedDict."""
        if not isinstance(job, SSSjob):
            raise TypeError("job must be an instance of SSSjob")
        self.jobs[job.job_identifier] = job
        
    def configure(self):
        '''Do the on disk setup of required files'''
        
        for jobname, job in self.jobs.items():
            script_content = self.generate_simple_shell_sequencing_content(**asdict(job))
            # now need to create/write the batch job using scheduler module
            directives=job.directives
            if not directives:
                directives = self.scheduler.default_directives # backwards compatibility. Don't love the coupling here!
            directives = directives + [self.scheduler.output_redirect.format(PATH=job.listing_prefix)] # Add the redirect of listings to directives > to improve.
            batch_job = BatchJob(user_script=script_content, job_directives=directives)
            batch_script = batch_job.construct_job_script(self.scheduler)
            write_shell_script(job.submission_script_fullpath, batch_script, mode='w')

            # Configure timers in timing file
            chunk_manager.init_tracking_file(chunk_file=job.sequencing_dates_file, 
                      tracking_file=job.tracking_file, 
                      timer_name=job.time_counter)

    def run(self): 
        """
        Submits the first batch job in the list to the queue. 
        """
        os.chdir(self.work_dir)
        job_identifier, job = self.jobs.popitem(last=False)
        submission_fullpath = job.submission_script_fullpath
        # Should use the scheduler submit command.
        subprocess.run(self.scheduler_submission_command.split() + [submission_fullpath])

    def generate_simple_shell_sequencing_content(self,
                                        submission_script_fullpath, 
                                        job_identifier, 
                                        user_script_to_source=None, 
                                        dependencies=None, 
                                        time_counter: str='',
                                        sequencing_dates_file=None,
                                        tracking_file=None,
                                        clean_scratch=True,
                                        **kwargs,
                                        ) -> List:
        """
        V Docstring out of date V
        Generate submission file content for the simple shell sequencer,  with depenedcy and resubmission logic, relying on 
        config/.simulation.time.state time tracking.  
        Inputs:
            script_name : str
                name / path of the file to write
            job_identifier : str
                string to insert into the job name / scratch directory name
            user_script_to_source : str
                name/fullpath of the script to run
            resubmit_from : path
                A location to do the submission from

        This is effectively a bootstraped imsi/shell sequencer. 
        """
        # This creates a list, whose content reflects the core sequencing logic of SSS

        datestr = get_date_string()

        content = [
            "#!/bin/bash",
            "\n# Imsi created shell environment file"
            f"# Simple Shell Sequencer Created on date: {datestr}\n", # add machine, compiler, experiment, model info?

            'with_venv() {',
            'local venv_path="$1"',
            'shift',
            '( source "$venv_path/bin/activate" && "$@" )',
            '}\n',

            # source required input information regarding env vars, settings and timers.
            f"source {self.run_config_dir}/computational_environment",
            f"source {self.run_config_dir}/shell_parameters",

            # Create and go to the run scratch directory
            "\n# Create a scratch directory\n",                                              
            f"IMSI_SCRATCH={self.sequencing_scratch_dir}/{self.runid}/{self.runid}_scratch_{job_identifier}_${{{time_counter}}}_$$",
            "mkdir -p $IMSI_SCRATCH\n",
            "cd $IMSI_SCRATCH\n\n",   

            # Parse timers for this job, and set appropriate shell variables
            f'with_venv "$IMSI_VENV" imsi chunk-manager shell-timer-file-from-tracker '
            f"--chunk-file {sequencing_dates_file} "
            f"--tracking-file {tracking_file} --timer-name {time_counter} "
            f"--prefix 'job' "
            f"--output-file={self.run_config_dir}/job_env_dates_{time_counter}\n",
            f"source {self.run_config_dir}/job_env_dates_{time_counter}\n\n"

            # Run the logic script provided 
            "# User defined scripting\n",
            f"source {user_script_to_source}\n",

            # Go back to the run directory
            "# Wrap and job cycling",
            f"cd {self.work_dir}",
        ]

        # Resubmit if necessary
        if time_counter:        
            content += [
                # Source timing file to determine restartability. The run script above would have altered this.
                f'INCREMENT_STATUS=$( with_venv "$IMSI_VENV" imsi chunk-manager increment '
                f"--chunk-file {sequencing_dates_file} "
                f"--tracking-file {tracking_file} "
                f"--timer-name {time_counter})\n"
                'if [ "${INCREMENT_STATUS}" == "0" ] ; then',
                f"   {self.scheduler_submission_command} {submission_script_fullpath}",
                'fi',
            ]
        # Submit dependencies if they exist:
        if dependencies:
            for dep in dependencies:
                content += [
                    f"   {self.scheduler_submission_command} {dep}"
                ]
        if clean_scratch:
            content += [
            "rm -rf $IMSI_SCRATCH"
            ]
        return content
    
    def to_json(self) -> str:
        # Convert to dictionary, handling OrderedDict conversion
        data = asdict(self)
        data['jobs'] = {k: asdict(v) for k, v in self.jobs.items()}
        return json.dumps(data, indent=4)
    
    def save_to_json(self, file_path: str):
        json_str = self.to_json()
        with open(file_path, 'w') as file:
            file.write(json_str)

    @staticmethod
    def from_json(json_str: str) -> 'SimpleShellSequencer':
        data = json.loads(json_str)
        data['jobs'] = OrderedDict((k, SSSjob(**v)) for k, v in data['jobs'].items())
        return SimpleShellSequencer(**data)

    @staticmethod
    def load_from_json(file_path: str) -> 'SimpleShellSequencer':
        with open(file_path, 'r') as file:
            json_str = file.read()
        return SimpleShellSequencer.from_json(json_str)

