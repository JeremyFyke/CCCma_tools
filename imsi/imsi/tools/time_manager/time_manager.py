import cftime
from imsi.tools.time_manager import cftime_utils 
from dataclasses import dataclass, field
from typing import List, Tuple, Type
from datetime import timedelta
import isodate
import re
import pdb #remove later
#from imsi.tools.time_manager.cftime_utils import parse_time

############################################################
# Durations allowed by IMSI
# PnY    or    PnYS     : duration in years
# PnM    or    PnMS     : duration in months
# PnD    or    PnDS     : duration in days
# PTnH   or    PTnHS    : duration in hours
# PTnM   or    PTnMS    : duration in minutes
# PTnS   or    PTnSS    : duration in seconds   RD: we probably don't need SS, maybe?
# Placing and "S" after the unit forces time segments 
# to fall on clean boundaries (start and end of months, e.g.),
# only after the FIRST segment.
# For example, if run_segment_start_date = 6000-01-15 and
# model_chunk_size = P1MS, the first segment will run 
# from Jan 15 to Jan 31, the second from Feb 1 to Feb 28/29, 
# the third from Mar 1 to Mar 31, etc. With P1M, however,
# each segment will start on the 15th of the month.
# Not all sequencers have this behavior enabled at present.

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


class Duration:
    def __init__(self, user_string: str):
        self.str = user_string
      
        #matches P or PT, integer, unit, and optional "S"
        #returns a string without "S" if found
        #the result will conform to iso8601 format
        str_match = re.match('(P)(T?)(\d+)(\D)(S?)$', self.str)

        if str_match:
            iso_format = f'{str_match.group(1)}{str_match.group(2)}{str_match.group(3)}{str_match.group(4)}'
        else:
            raise ValueError(f'Improper duration specified: {self.str}')

        self.duration = isodate.parse_duration(iso_format)
        self.unit = f'{str_match.group(4)}{str_match.group(5)}'

        if str_match.group(5):
            #if there is the trailing "S" denoting start of duration units
            self.adjust_start = True
        else: 
            self.adjust_start = False

class SimStartStop:
    def __init__(self, calendar: str, run_start: str, run_stop: str,
                 run_segment_start: str, run_segment_stop):

        self.calendar = cftime_utils.get_date_type(calendar)
        self.run_start_time = SimStartDateTime(run_start, calendar).time
        self.run_stop_time = SimStopDateTime(run_stop, calendar).time
        self.run_segment_start_time = SimStartDateTime(run_segment_start, calendar).time
        self.run_segment_stop_time = SimStopDateTime(run_segment_stop, calendar).time
    
    @classmethod
    def from_kwargs(cls, **kwargs):
        '''
        Instantiate SimStarStop instance from KW args
        '''
        calendar = kwargs.get('calendar', 'noleap')

        run_start_time = kwargs.get('run_start_time')
        run_stop_time = kwargs.get('run_stop_time')
        run_segment_start_time = kwargs.get('run_segment_start_time')
        run_segment_stop_time = kwargs.get('run_segment_stop_time')
        
        return cls(calendar, run_start_time, run_stop_time, run_segment_start_time, run_segment_stop_time)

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
        return formatted_time_vars

class SimTimer:
    '''
    A generic class for holding chunk info
    '''
    def __init__(self, name: str, calendar:str, 
                 start: SimStartDateTime, 
                 stop: SimStopDateTime, chunk_duration: str,
                 date_prefix: str, chunk_prefix: str):

        self.name = name
        self.calendar = calendar
        self.start = start
        self.stop = stop
        self.date_prefix = date_prefix
        self.chunk_prefix = chunk_prefix
        self.chunk_size_str = chunk_duration
        self.ChunkDuration = Duration(chunk_duration)
        (self.ChunkIndexStart, 
        self.ChunkIndexStop) = self._generate_job_start_end_date_lists(self.start,
                                                                self.stop, 
                                                                self.ChunkDuration)
        self.NumChunks = len(self.ChunkIndexStart)
                 
    @classmethod
    def from_iso(cls, name, start, stop, ChunkDuration, date_prefix, 
                 chunk_prefix, calendar='noleap'):
        '''
        Instantiate a SimulationTime instance from iso8601 strings

        Parse times into CFTIMES, using start/end logic
        '''
        StartTime = SimStartDateTime(start, calendar).time
        StopTime = SimStopDateTime(stop, calendar).time        
        return cls(name, calendar, StartTime, StopTime, ChunkDuration, date_prefix, chunk_prefix)
    
    def get_chunk_by_index(self, index):
        return (self.ChunkIndexStart[index], self.ChunkIndexStop[index])
    
    def _generate_job_start_end_date_lists(self, start: cftime.datetime, end: cftime.datetime, duration: Duration, periods = None, adjust_start = True):
        start_times = [start]
        # stop_times = [start - timedelta(seconds=1)]  #RD: not sure if this needs to be here 
        stop_times = [start + duration.duration - timedelta(seconds=1)]

        if duration.adjust_start:
            adjusted_start = cftime_utils.adjust_start_date(start, duration)
        else:
            adjusted_start = start
        time_gen = time_interval_generator(adjusted_start, duration.duration)

        if periods is not None:  #RD: I think this can be safely removed, if we are requiring users to enter an iso8601 duration
            # Generate exactly 'periods' number of times
            for _ in range(periods):
                start_times.append(next(time_gen))
            end_time_tmp = next(time_gen) - timedelta(seconds=1)
        elif end is not None:
            # Generate times until the end_time is reached
            for current_time, prev_stop_time in time_gen:
                #print(current_time, end)
                if current_time > end:
                    break
                start_times.append(current_time)
                stop_times.append(prev_stop_time)
            end_time_tmp = end
        else:
            raise ValueError("Either 'end_time' or 'periods' must be specified.")

        if stop_times[-1] > end:
            stop_times[-1] = end

        return start_times, stop_times
        
    def shell_formatted_time_vars(self):
        """
        Create a dict of formatted time/chunk vars to meet the current canesm scripting interface
        """
        formatted_time_vars= {f'number_of_{self.chunk_prefix}s': self.NumChunks}

        # Need to assess where this is needed and if there's another way
        multiplier = int(self.ChunkDuration.duration.months)
        formatted_time_vars[f'{self.chunk_prefix}_size_months'.upper()] = multiplier

        formatted_time_vars[f'{self.chunk_prefix}_size'] = self.chunk_size_str

        return formatted_time_vars

def SimTimeFactory(run_dates: dict, timer_name: str):
    #special function for generating specific well-known run timers
    #overlays SimTimer and selects the correct run_dates based on argument

    timer_map = {  'model_submission_job'   : {'date_prefix': 'run_segment',
                                               'chunk_prefix': 'model_chunk'},
                   'model_execution_loop'   : {'date_prefix': 'run_segment',
                                               'chunk_prefix': 'model_internal_chunk'},   
                   'postproc_submission_job': {'date_prefix': 'run_segment',
                                               'chunk_prefix': 'postproc_chunk'}
                }

    date_prefix = timer_map[timer_name]['date_prefix']
    chunk_prefix = timer_map[timer_name]['chunk_prefix']

    return SimTimer.from_iso(timer_name, 
                             run_dates[f'{date_prefix}_start_time'],
                             run_dates[f'{date_prefix}_stop_time'],
                             run_dates[f'{chunk_prefix}_size'],
                             date_prefix,
                             chunk_prefix )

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
        
        self.model_chunk_size = Duration(model_chunk_size)
        self.model_internal_chunk_size = Duration(model_internal_chunk_size)
        self.postproc_chunk_size = Duration(postproc_chunk_size)

        # # check_chunk_sizes(model_chunk_size, model_internal_chunk_size)  #come back to this!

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
        # pdb.set_trace()
        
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

        # This is a hack to just put in the duration multiplier, assuming it is in months.    
        for chunk in ['model_chunk_size', 'model_internal_chunk_size', 'postproc_chunk_size']:
            #multiplier, _ = cftime_utils.parse_frequency(getattr(self, chunk))
            multiplier = int(getattr(self, chunk).duration.months)
            formatted_time_vars[chunk.upper()] = multiplier
        return formatted_time_vars

    def _generate_job_start_end_date_lists(self, start: cftime.datetime, end: cftime.datetime, duration: Duration, periods = None, adjust_start = True):
        start_times = [start]
        # stop_times = [start - timedelta(seconds=1)]  #RD: not sure if this needs to be here 
        stop_times = [start + duration.duration - timedelta(seconds=1)]

        if duration.adjust_start:
            adjusted_start = cftime_utils.adjust_start_date(start, duration)
        else:
            adjusted_start = start
        time_gen = time_interval_generator(adjusted_start, duration.duration)

        if periods is not None:  #RD: I think this can be safely removed, if we are requiring users to enter an iso8601 duration
            # Generate exactly 'periods' number of times
            for _ in range(periods):
                start_times.append(next(time_gen))
            end_time_tmp = next(time_gen) - timedelta(seconds=1)
        elif end is not None:
            # Generate times until the end_time is reached
            for current_time, prev_stop_time in time_gen:
                #print(current_time, end)
                if current_time > end:
                    break
                start_times.append(current_time)
                stop_times.append(prev_stop_time)
            end_time_tmp = end
        else:
            raise ValueError("Either 'end_time' or 'periods' must be specified.")

        if stop_times[-1] > end:
            stop_times[-1] = end

        return start_times, stop_times

def check_chunk_sizes(model_chunk_size, model_internal_chunk_size):
    unit_mapping = {       #compare year and month by # months (non-physical units), others by seconds (physical units)
        'YS': 12,           
        'MS': 1,
        'D': 86400,
        'H': 3600,
        'h': 3600,
        'T': 60,
        'min': 60,
        'm': 60,
        'S': 60,
        's': 60
    }

    model_chunk_val, model_chunk_unit = cftime_utils.parse_frequency(model_chunk_size)
    internal_chunk_val, internal_chunk_unit = cftime_utils.parse_frequency(model_internal_chunk_size)

    if model_chunk_unit == internal_chunk_unit:
        if internal_chunk_val > model_chunk_val:
            raise ValueError( f"You've set model_internal_chunk_size={model_internal_chunk_size} and model_chunk_size={model_chunk_size}, but model_internal_chunk_size must be <= model_chunk_size!")



def time_interval_generator(start_time, duration):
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
        # Add the duration to the current time
        current_time = current_time + duration

        prev_stop_time = current_time + duration - timedelta(seconds=1)

        # Yield the current time
        yield current_time, prev_stop_time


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
        #formatted_time_vars[prefix + '_date'] = this_cftime.strftime("%Y-%m-%dT%H:%M:%S")
        formatted_time_vars[prefix + '_date'] = this_cftime.isoformat(timespec='seconds')  #iso8601 format, truncated at seconds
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
