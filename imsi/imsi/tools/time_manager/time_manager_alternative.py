import cftime
from imsi.tools.time_manager import cftime_utils 
from dataclasses import dataclass, field
from typing import List, Tuple, Type
from datetime import timedelta
from cftime_utils import parse_time
import xarray
@dataclass
class SimDateTime:
    """
    Base class for representing an individual time point.
    
    Attributes:
        time_string (str): The time string in ISO 8601 format.
        calendar (str): The calendar type.
        time (cftime.datetime): Parsed cftime datetime object.
        cftime_calendar (Type[cftime.datetime]): cftime calendar class.
    """
    time_string: str
    calendar: str = 'noleap'
    time: cftime.datetime = field(init=False)
    cftime_calendar: Type[cftime.datetime] = field(init=False)

    def __post_init__(self):
        self.cftime_calendar = cftime_utils.get_date_type(self.calendar)

@dataclass
class SimStartDateTime(SimDateTime):
    """Class for handling the start time of a simulation."""
    
    def __post_init__(self):
        super().__post_init__()
        self.time = parse_time(self.time_string, self.cftime_calendar, date_type='start')

@dataclass
class SimStopDateTime(SimDateTime):
    """Class for handling the stop time of a simulation."""
    
    def __post_init__(self):
        super().__post_init__()
        self.time = parse_time(self.time_string, self.cftime_calendar, date_type='end')

class SimTimer:
    '''
    A generic class for holding chunk info
    '''
    def __init__(self, name: str, calendar:str, 
                 start: SimStartDateTime, 
                 stop: SimStopDateTime, chunk_duration: str):

        self.name = name
        self.calendar = calendar
        self.start = start
        self.stop = stop
        self.ChunkDuration = chunk_duration
        (self.ChunkIndexStart, 
        self.ChunkIndexStop) = generate_job_start_end_date_lists(self.start,
                                                                 self.stop, 
                                                                 self.ChunkDuration,
                                                                 self.calendar)
        self.NumChunks = len(self.ChunkIndexStart)
                 
    @classmethod
    def from_iso(cls, name, start, stop, ChunkDuration, calendar='noleap'):
        '''
        Instantiate a SimulationTime instance from iso8061 strings

        Parse times into CFTIMES, using start/end logic
        '''
        StartTime = SimStartDateTime(start, calendar).time
        StopTime = SimStopDateTime(stop, calendar).time        
        return cls(name, calendar, StartTime, StopTime, ChunkDuration)
    
    def get_chunk_by_index(self, index):
        return (self.ChunkIndexStart[index], self.ChunkIndexStop[index])


## VVV to replace with functions from time2, and get rid of xarray VVVV
def generate_job_start_end_date_lists(start: cftime.datetime, stop: cftime.datetime, duration: str, 
                                      calendar: str):
    '''
        Get an array of job start and stop dates, given "segement" start and stop dates, and a duration
        of chunking.
        Uses xarray date range generation, and frequency conventions
    Args:
        start (cftime.datetime): The starting time.
        stop (cftime.datetime): The ending time.
        duration (str): The duration specifying the step size.
        calendar (str): The calendar (normally 'noleap')
    Returns:
        (job_start_array, job_end_array)  (tuple): tuple of lists containing cftimes of job start/ends
    '''
    # use xarray to generate a cftime_range. This requires quite a few functions/classes to achieve,
    # so they we not replicated here (but could be considered for stability and to remove xarray dependency,
    # which is probably an overkill dependency since only some cftime functionality is being used)
    #offset = cftime_offsets.to_offset(frequency)
    #return list(cftime_offsets._generate_range(start, end, None, offset))
    #nchunks = len(all_starts_times)
    #return nchunks
    # We must adjust the start, to handle cases, for example:
    # start='2000-01-02', end='2000-12-31'
    # which will lead to the range starting at '2000-02-01' if frequency is 'MS'  
    adjusted_start = cftime_utils.adjust_start_date(start, duration) # this function should be replaced as it is limited
    job_starts = list(xarray.cftime_range(adjusted_start, stop, periods=None, freq=duration, calendar=calendar))
    job_starts[0] = start # We want the first element to be the actual specified start; All other fields will fall on a period boundary
    job_ends = list(xarray.cftime_range(adjusted_start, periods=len(job_starts) + 1, 
                                        freq=duration, calendar=calendar) 
                        - timedelta(seconds=1) # shift back 1 second from start times to get end times
                    )[1::]                     # Do not use the first element (not an end time)
    job_ends[-1] = stop # We want the last element to be the actual specified end; 
    return (job_starts, job_ends)


def example_usage():
    run_dates = {
        'run_segment_start_time': '6000-01',
        'run_segment_stop_time': '6001-01-01',
        'model_chunk_size': '1MS',
        'postproc_chunk_size': '12MS'
    }
    run_segement_timer = SimTimer.from_iso('run_segement_timer',
                                           run_dates['run_segment_start_time'],
                                           run_dates['run_segment_stop_time'],
                                           run_dates['model_chunk_size'])
    postproc_timer = SimTimer.from_iso('postproc_timer',
                                           run_dates['run_segment_start_time'],
                                           run_dates['run_segment_stop_time'],
                                           run_dates['postproc_chunk_size'])
    print(run_segement_timer.name, ':', run_segement_timer.NumChunks, run_segement_timer.start, run_segement_timer.stop)
    print(postproc_timer.name, ':', postproc_timer.NumChunks, postproc_timer.start, postproc_timer.stop)
    print(postproc_timer.ChunkIndexStart)

if __name__ == '__main__':
   example_usage()
