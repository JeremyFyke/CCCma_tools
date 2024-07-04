import re
import cftime
import xarray
from datetime import timedelta
from imsi.shell_interface.cftime_utils import get_date_type, adjust_start_date, _parse_time, parse_frequency
class SimulationTime:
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
        self.cftime_calendar = get_date_type(self.calendar)

        self.run_start_time = run_start_time
        self.run_stop_time = run_stop_time
        self.run_segment_start_time = run_segment_start_time
        self.run_segment_stop_time = run_segment_stop_time
        
        self.model_chunk_size = model_chunk_size
        self.model_internal_chunk_size = model_internal_chunk_size
        self.postproc_chunk_size = postproc_chunk_size

        (self.model_outer_job_start_list, 
         self.model_outer_job_end_list) = self._get_job_start_end_date_lists(self.run_segment_start_time, 
                                                                            self.run_segment_stop_time, 
                                                                            self.model_chunk_size)
        (self.model_inner_job_start_list,
         self.model_inner_job_end_list) = self._get_job_start_end_date_lists(self.run_segment_start_time, 
                                                                                 self.run_segment_stop_time, 
                                                                                 self.model_internal_chunk_size)
        
        (self.postproc_job_start_list,
         self.postproc_job_end_list) = self._get_job_start_end_date_lists(self.run_segment_start_time, 
                                                                                self.run_segment_stop_time, 
                                                                                self.postproc_chunk_size)

        self.number_of_model_chunks = len(self.model_outer_job_start_list)
        self.number_of_model_inner_chunks = len(self.model_inner_job_start_list)
        self.number_of_postproc_chunks = len(self.postproc_job_start_list)
        
    @classmethod
    def from_kwargs(cls, **kwargs):
        '''
        Instantiate a SimulationTime instance from KW args

        Parse times into CFTIMES, using start/end logic
        '''
        calendar = kwargs.get('calendar', 'noleap')
        cftime_calendar = get_date_type(calendar)

        run_start_time = _parse_time(kwargs.get('run_start_time'), cftime_calendar)
        run_stop_time = _parse_time(kwargs.get('run_stop_time'), cftime_calendar, date_type='end')
        run_segment_start_time = _parse_time(kwargs.get('run_segment_start_time'), cftime_calendar)
        run_segment_stop_time = _parse_time(kwargs.get('run_segment_stop_time'), cftime_calendar, date_type='end')
        
        model_chunk_size = kwargs.get('model_chunk_size')
        model_internal_chunk_size = kwargs.get('model_internal_chunk_size')
        postproc_chunk_size = kwargs.get('postproc_chunk_size')
        
        return cls(calendar, run_start_time, run_stop_time, run_segment_start_time, run_segment_stop_time,
                   model_chunk_size, model_internal_chunk_size, postproc_chunk_size)

    def _validate_chunk_sizes(self):
        """
        Validate that chunk sizes divide evenly.
        """      
        #if self.number_of_model_chunks % self.model_internal_chunk_months != 0:
        #    raise ValueError("Internal model chunk size doesn't divide evenly into the model job chunk size")

        #if self.number_of_postproc_chunks % self.number_of_model_chunks != 0:
        #    raise ValueError("Model job chunk size doesn't divide evenly into the postprocessing chunk size")
    
    # this should be useful in downstream infrastructure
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

    def _format_time_vars(self):
        """
        Create a dict of formatted time/chunk vars to meet the current canesm scripting interface
        """
        dates2process=['run_start_time', 'run_stop_time', 'run_segment_start_time', 'run_segment_stop_time']
        formatted_time_vars={}
        for d in dates2process:
            this_cftime = getattr(self, d)
            base_variable = d.replace('_time', '')
            formatted_time_vars[base_variable + '_date'] = this_cftime.strftime("%Y-%m-%d")
            for freq in ['year', 'month', 'day', 'hour', 'minute', 'second']:
                formatted_time_vars[base_variable + '_' + freq] = getattr(this_cftime, freq)
        
        for chunk in ['number_of_model_chunks', 'number_of_model_inner_chunks', 
                      'number_of_postproc_chunks']:
            formatted_time_vars[chunk] = getattr(self, chunk)


        # This is a hack to just put in the duration mulitplier, assuming it is in months.    
        for chunk in ['model_chunk_size', 'model_internal_chunk_size', 'postproc_chunk_size']:
            mulitplier, _ = parse_frequency(getattr(self, chunk))
            formatted_time_vars[chunk] = mulitplier
        return formatted_time_vars

    def _get_job_start_end_date_lists(self, start: cftime.datetime, end: cftime.datetime, duration: str):
        '''
            Get an array of job start and end dates, given "segement" start and end dates, and a duration
            of chunking.

            Uses xarray date range generation, and frequency conventions

        Args:
            start (cftime.datetime): The starting time.
            end (cftime.datetime): The ending time.
            duration (str): The duration specifying the step size.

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
        adjusted_start = adjust_start_date(start, duration) # this function should be replaced as it is limited
        job_starts = list(xarray.cftime_range(adjusted_start, end, periods=None, freq=duration, calendar=self.calendar))
        job_starts[0] = start # We want the first element to be the actual specified start; All other fields will fall on a freq boundary
        job_ends = list(xarray.cftime_range(adjusted_start, periods=len(job_starts) + 1, 
                                            freq=duration, calendar=self.calendar) - timedelta(seconds=1))[1::] # shift it back one
        job_ends[-1] = end # We want the last element to be the actual specified end; 
        return (job_starts, job_ends) 

def test():
    # Basic test
    args = {
        'run_start_time': '6000-01-05',
        'run_stop_time': '6009-12',
        'run_segment_start_time': '6000-01-05 17',
        'run_segment_stop_time': '6000-01-06 17',
        'model_chunk_size': '26H',
        'model_internal_chunk_size': '12MS',
        'postproc_chunk_size': '12MS',
    }

    simulation_vars = SimulationTime.from_kwargs(**args)
    print(simulation_vars.get_time_var('run_segment_start_time', 'year', '04d'))
    tvars  = simulation_vars._format_time_vars()
    import json
    print(json.dumps(tvars, indent=2))
    #print("\n")
    for (s,e) in zip(simulation_vars.model_outer_job_start_list, simulation_vars.model_outer_job_end_list):
        print(s, '   --   ', e)
    ##print("\n")
    #[print(d) for d in simulation_vars.model_inner_chunk_start_list]

if __name__ == "__main__":
    test()
