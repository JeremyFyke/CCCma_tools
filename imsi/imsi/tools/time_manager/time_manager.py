import cftime
from imsi.tools.time_manager import cftime_utils 
from dataclasses import dataclass, field
from typing import List, Tuple, Type
from datetime import timedelta
#from imsi.tools.time_manager.cftime_utils import parse_time
import imsi.tools.time_manager.time2 as time2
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
        self.time = cftime_utils.parse_time(self.time_string, self.cftime_calendar, date_type='start')

@dataclass
class SimStopDateTime(SimDateTime):
    """Class for handling the stop time of a simulation."""
    
    def __post_init__(self):
        super().__post_init__()
        self.time = cftime_utils.parse_time(self.time_string, self.cftime_calendar, date_type='end')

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


class SimTimer2:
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
        # (self.ChunkIndexStart, 
        # self.ChunkIndexStop) = generate_job_start_end_date_lists(self.start,
        #                                                          self.stop, 
        #                                                          self.ChunkDuration,
        #                                                          self.calendar)
        delta = cftime_utils.parse_frequency(chunk_duration)
        thingie = cftime_utils.apply_duration(start, chunk_duration)
        (self.ChunkIndexStart, self.ChunkIndexStop) = time2.generate_time_index(self.start,
                                                        self.ChunkDuration,
                                                        end_time=self.stop,alt=True)
        #self.ChunkIndexStop = time2.generate_time_index(self.stop,
        #                                                self.ChunkDuration,
        #                                                end_time=self.stop,alt=True)                                        
        #self.NumChunks = len(self.ChunkIndexStart)
                 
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

class SimulationTime:
    #temporary class to mimic the current usage in time_manager:SimulationTime,
    #but without xarray dependence
    #probably will refactor this
    """
    A class to store simulation time variables and provide a few utility functions

    Attributes:
        calendar: cftime calendar type to use for parsing dates
        run_start_time (cftime.datetime): Start time of the entire simulation.
        run_stop_time (cftime.datetime): Stop time of the entire simulation.
        run_segment_start_time (cftime.datetime): Start time for the current portion of the simulation.
        run_segment_stop_time (cftime.datetime): Stop time for the current portion of the simulation.
        model_chunk_size (str): Length of each model submission (pandas/xr frequency).
        model_internal_chunk_size (str): Length of internal chunking within each model submission (pandas/xr frequency).
        postproc_chunk_size (str): Length of the postprocessing jobs (pandas/xr frequency).
    """

    def __init__(self, calendar: str, run_start_time: cftime.datetime, run_stop_time: cftime.datetime,
                 run_segment_start_time: cftime.datetime, run_segment_stop_time: cftime.datetime,
                 model_chunk_size: str, model_internal_chunk_size: str, 
                 postproc_chunk_size: str):
        self.calendar = calendar
        self.cftime_calendar = cftime_utils.get_date_type(self.calendar) 

        self.run_start_time = run_start_time
        self.run_stop_time = run_stop_time
        self.run_segment_start_time = run_segment_start_time
        self.run_segment_stop_time = run_segment_stop_time
        self.restart_date = self.run_segment_start_time - timedelta(seconds=1)
        
        self.model_chunk_size = model_chunk_size
        self.model_internal_chunk_size = model_internal_chunk_size
        self.postproc_chunk_size = postproc_chunk_size

        (self.model_submission_job_start_list, 
         self.model_submission_job_stop_list) = self._generate_job_start_end_date_lists(self.run_segment_start_time, 
                                                                            self.run_segment_stop_time, 
                                                                            self.model_chunk_size)
        (self.model_execution_loop_start_list,
         self.model_execution_loop_stop_list) = self._generate_job_start_end_date_lists(self.run_segment_start_time, 
                                                                                 self.run_segment_stop_time, 
                                                                                 self.model_internal_chunk_size)
        
        (self.postproc_submission_job_start_list,
         self.postproc_submission_job_stop_list) = self._generate_job_start_end_date_lists(self.run_segment_start_time, 
                                                                                self.run_segment_stop_time, 
                                                                                self.postproc_chunk_size)

        self.number_of_model_chunks = len(self.model_submission_job_start_list)
        self.number_of_model_inner_chunks = len(self.model_execution_loop_start_list)
        self.number_of_postproc_chunks = len(self.postproc_submission_job_start_list)
        
    @classmethod
    def from_kwargs(cls, **kwargs):
        '''
        Instantiate a SimulationTime instance from KW args

        Parse times into CFTIMES, using start/end logic
        '''
        calendar = kwargs.get('calendar', 'noleap')
        cftime_calendar = cftime_utils.get_date_type(calendar)

        run_start_time = cftime_utils.parse_time(kwargs.get('run_start_time'), cftime_calendar)
        run_stop_time = cftime_utils.parse_time(kwargs.get('run_stop_time'), cftime_calendar, date_type='end')
        run_segment_start_time = cftime_utils.parse_time(kwargs.get('run_segment_start_time'), cftime_calendar)
        run_segment_stop_time = cftime_utils.parse_time(kwargs.get('run_segment_stop_time'), cftime_calendar, date_type='end')
        
        model_chunk_size = kwargs.get('model_chunk_size')
        model_internal_chunk_size = kwargs.get('model_internal_chunk_size')
        postproc_chunk_size = kwargs.get('postproc_chunk_size')
        
        return cls(calendar, run_start_time, run_stop_time, run_segment_start_time, run_segment_stop_time,
                   model_chunk_size, model_internal_chunk_size, postproc_chunk_size)

   
    # this could be useful in downstream infrastructure, but not explicitly used yet
    def get_time_var(self, time_var: str, component: str, format_spec: str) ->str:
        """
        Retrieve a formatted time variable component.

        Args:
            time_var (str): The base time variable name (e.g., 'run_start_time').
            component (str): The component of the time variable (e.g., 'month').
            format_spec (str): The format specification for the output (e.g., '02d').
        Return: 
            The formatted component string.
        """
        time_obj = getattr(self, time_var)
        value = getattr(time_obj, component)
        return f"{value:{format_spec}}"

    def shell_formatted_time_vars(self):
        """
        Create a dict of formatted time/chunk vars to meet the current canesm scripting interface
        """
        dates2process={'run_start': self.run_start_time, 
                       'run_stop': self.run_stop_time, 
                       'run_segment_start': self.run_segment_start_time, 
                       'run_segment_stop': self.run_segment_stop_time
                       }
        
        formatted_time_vars=format_time_vars(dates2process)
        
        for chunk in ['number_of_model_chunks', 'number_of_model_inner_chunks', 
                      'number_of_postproc_chunks']:
            formatted_time_vars[chunk] = getattr(self, chunk)

        # This is a hack to just put in the duration mulitplier, assuming it is in months.    
        for chunk in ['model_chunk_size', 'model_internal_chunk_size', 'postproc_chunk_size']:
            mulitplier, _ = cftime_utils.parse_frequency(getattr(self, chunk))
            formatted_time_vars[chunk.upper()] = mulitplier
        return formatted_time_vars

    def _generate_job_start_end_date_lists(self, start: cftime.datetime, end: cftime.datetime, duration: str, periods = None):
        time_index = []

        adjusted_start = cftime_utils.adjust_start_date(start, duration)
        time_gen = time_interval_generator_alt(adjusted_start, duration)

        if periods is not None:
            # Generate exactly 'periods' number of times
            for _ in range(periods):
                time_index.append(next(time_gen))
            end_time_tmp = next(time_gen) - timedelta(seconds=1)
        elif end is not None:
            # Generate times until the end_time is reached
            for current_time in time_gen:
                #print(current_time, end)
                if current_time > end:
                    break
                time_index.append(current_time)
            end_time_tmp = end
        else:
            raise ValueError("Either 'end_time' or 'periods' must be specified.")
        
        #dirty trick! need to think about how to do this more carefully
        time_index[0] = start

        #generate stop times, stupid method v1.0
        stop_times = []
        for itime in range(1,len(time_index)):
            stop_times.append(time_index[itime] - timedelta(seconds=1))
        stop_times.append(end_time_tmp)

        return time_index, stop_times

        
def time_interval_generator_alt(start_time, duration):
    """
    Generator that yields cftime objects, starting from `start_time`, and
    increments by `duration` each time it's called.

    Distinct from above in that it takes a string duration and calls
    apply_duration, which allows iterating months and years instead of days
    
    :param start_time: A cftime object representing the starting time
    :param duration: string from IMSI json 
    """
    current_time = start_time

    while True:
        # Yield the current time
        yield current_time
        
        # Add the duration to the current time
        current_time = cftime_utils.apply_duration(current_time, duration)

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

# Likely be useful for downstream
def format_time_vars(time_dict: dict) -> dict:
    """
    Break a dicts of specified cftime's into component elements (date, year, month, day, hour, minute, second)
    and return a dict of these.

    The keys in the input dict are used to label the elements returned in the output dict

    Example:
        format_time_vars({'run_start' : cftime.DatetimeNoLeap(2016,1,4)} )
             {'run_start_year' : '2016'
              'run_start_month' : '1'...
             }
    """
    formatted_time_vars={}
    for prefix, this_cftime in time_dict.items():
        formatted_time_vars[prefix + '_date'] = this_cftime.strftime("%Y-%m-%d")
        for freq in ['year', 'month', 'day', 'hour', 'minute', 'second']:
            formatted_time_vars[prefix + '_' + freq] = getattr(this_cftime, freq)
    return formatted_time_vars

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
