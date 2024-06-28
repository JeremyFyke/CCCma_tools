import re
import cftime
import xarray
from xarray.coding import cftime_offsets
#from xarray.coding.cftime_offsets import to_cftime_datetime
from datetime import timedelta

class SimulationTime:
    """
    A class to manage simulation time variables.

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

    def __init__(self, **kwargs):
        self.calendar = kwargs.get('calendar', 'noleap')
        self.cftime_class = _get_cftime_class(self.calendar)

        self.run_start_time = self._parse_time(kwargs.get('run_start_time'))
        self.run_stop_time = self._parse_time(kwargs.get('run_stop_time'), date_type='end')
        self.run_segment_start_time = self._parse_time(kwargs.get('run_segment_start_time'))
        self.run_segment_stop_time = self._parse_time(kwargs.get('run_segment_stop_time'), date_type='end')
        
        self.model_chunk_size = kwargs.get('model_chunk_size')
        self.model_internal_chunk_size = kwargs.get('model_internal_chunk_size')
        self.postproc_chunk_size = kwargs.get('postproc_chunk_size')

        self.model_outer_chunk_start_list = self._get_chunk_start_list(self.run_segment_start_time, self.run_segment_stop_time, self.model_chunk_size)
        self.model_inner_chunk_start_list = self._get_chunk_start_list(self.run_segment_start_time, self.run_segment_stop_time, self.model_internal_chunk_size)
        self.postproc_chunk_start_list = self._get_chunk_start_list(self.run_segment_start_time, self.run_segment_stop_time, self.postproc_chunk_size)

        self.number_of_model_chunks = len(self.model_outer_chunk_start_list)
        self.number_of_model_inner_chunks = len(self.model_inner_chunk_start_list)
        self.number_of_postproc_chunks = len(self.postproc_chunk_start_list)
        self._validate_chunk_sizes()
                
        #self._generate_time_vars()

    # Possibly replacable with xarray.coding.to_cftime_datetime, but that does not have start/end logic.
    # Need to make iso-8061 compatible
    def _parse_time(self, time_str, date_type='start'):
        """
        Parse a time string in the format YYYY[:MM][:DD][:HH] and return a cftime date-time object
        for the specified calendar type. Defaults to DatetimeNoLeap if no calendar is specified.

        Args:
            time_str (str): The time string to parse.
            calendar (str): The calendar type (default is 'noleap').
            date_type (str): Specifies if the date is a 'start' or 'end' date (default is 'start').

        Returns:
            cftime object: The parsed date-time object for the specified calendar.
        """
        if not time_str:
            raise ValueError("Time string must be provided")

        parsed, resolution = _parse_iso8601_with_reso(self.cftime_class, time_str)
        start, end = _parsed_string_to_bounds(self.cftime_class, resolution, parsed)

        if date_type == 'start':
            return start
        elif date_type == 'end':
            return end
        else:
            raise ValueError('date_type must be "start" or "end"')

    def _validate_chunk_sizes(self):
        """
        Validate that chunk sizes divide evenly.
        """      
        #if self.number_of_model_chunks % self.model_internal_chunk_months != 0:
        #    raise ValueError("Internal model chunk size doesn't divide evenly into the model job chunk size")

        #if self.number_of_postproc_chunks % self.number_of_model_chunks != 0:
        #    raise ValueError("Model job chunk size doesn't divide evenly into the postprocessing chunk size")
    
    # this should be useful in downstream infrastructure
    def get_time_var(self, time_var, component, format_spec):
        """
        Retrieve a formatted time variable component.

        :param time_var: The base time variable name (e.g., 'run_start_time').
        :param component: The component of the time variable (e.g., 'month').
        :param format_spec: The format specification for the output (e.g., '02d').
        :return: The formatted component string.
        """
        time_obj = getattr(self, time_var)
        print(time_obj)
        value = getattr(time_obj, component)
        return f"{value:{format_spec}}"

    def _format_time_vars(self):
        """
        Generate and set the simulation time variables.
        """
        dates2process=['run_start_time', 'run_stop_time', 'run_segment_start_time', 'run_segment_stop_time']
        formatted_time_vars={}
        for d in dates2process:
            this_cftime = getattr(self, d)
            formatted_time_vars[d + '_date'] = this_cftime.strftime("%Y-%m-%d")
            for freq in ['year', 'month', 'day', 'hour', 'minute', 'second']:
                formatted_time_vars[d + '_' + freq] = getattr(this_cftime, freq)
        
        for chunk in ['number_of_model_chunks', 'number_of_model_inner_chunks', 'number_of_postproc_chunks']:
            formatted_time_vars[chunk] = getattr(self, chunk)

        return formatted_time_vars

    def _get_chunk_start_list(self, start: cftime.datetime, end: cftime.datetime, frequency: str):
        '''
            Get all the dates that occur at "frequency" between start and end date, i.e. the chunk
            start dates.

            Uses xarray date range generation, and frequency conventions

        Args:
            start (cftime.datetime): The starting time.
            end (cftime.datetime): The ending time.
            duration (str): The duration specifying the step size.

        Returns:
            List of cftimes
        '''
        # use xarray to generate a cftime_range. This requires quite a few functions/classes to achieve,
        # so they we not replicated here (but could be considered for stability and to remove xarray dependency,
        # which is probably overkill since only some cftime functionality is being used)
        #offset = cftime_offsets.to_offset(frequency)
        #return list(cftime_offsets._generate_range(start, end, None, offset))
        #nchunks = len(all_starts_times)
        #return nchunks

        # We must adjust the start, to handle cases, for example:
        # start='2000-01-02', end='2000-12-31'
        # which will lead to the range starting at '2000-02-01' if frequency is 'MS'  
        adjusted_start = adjust_start_date(start, frequency) 
        cfrange = list(xarray.cftime_range(adjusted_start, end, periods=None, freq=frequency, calendar=self.calendar))
        cfrange[0] = start # We want the first element to be the actual specified start; All other fields will fall on a freq boundary
        return cfrange


def _get_cftime_class(calendar='noleap'):
    """
    Return the appropriate cftime class for the specified calendar type.
    Args:
        calendar (str): The calendar type.
    Returns:
        class: The corresponding cftime class.
    Raises:
        ValueError: If the specified calendar type is not supported.
    """
    # Replaceable with xarray functions
    calendars = {
        'noleap': cftime.DatetimeNoLeap,
        'gregorian': cftime.DatetimeGregorian,
        'julian': cftime.DatetimeJulian,
        'standard': cftime.DatetimeProlepticGregorian,
        '360_day': cftime.Datetime360Day,
        # Add other calendars as needed
    }
    cftime_class = calendars.get(calendar.lower())
    if not cftime_class:
        raise ValueError(f"Unsupported calendar type: {calendar}")
    return cftime_class

def named(name, pattern):
    return "(?P<" + name + ">" + pattern + ")"

def optional(x):
    return "(?:" + x + ")?"

def trailing_optional(xs):
    if not xs:
        return ""
    return xs[0] + optional(trailing_optional(xs[1:]))

# borrowed from xarray
def build_pattern(date_sep=r"\-", datetime_sep=r"T", time_sep=r"\:"):
    pieces = [
        (None, "year", r"\d{4}"),
        (date_sep, "month", r"\d{2}"),
        (date_sep, "day", r"\d{2}"),
        (datetime_sep, "hour", r"\d{2}"),
        (time_sep, "minute", r"\d{2}"),
        (time_sep, "second", r"\d{2}"),
    ]
    pattern_list = []
    for sep, name, sub_pattern in pieces:
        pattern_list.append((sep if sep else "") + named(name, sub_pattern))
        # TODO: allow timezone offsets?
    return "^" + trailing_optional(pattern_list) + "$"


_BASIC_PATTERN = build_pattern(date_sep="", time_sep="")
_EXTENDED_PATTERN = build_pattern()
_CFTIME_PATTERN = build_pattern(datetime_sep=" ")
_PATTERNS = [_BASIC_PATTERN, _EXTENDED_PATTERN, _CFTIME_PATTERN]

# borrowed from xarray
def parse_iso8601_like(datetime_string):
    '''
    Given a time string, return a dict, with keys of
    year, month, day, hour, minute, second, and the values
    being the integer date value, or None if it was not
    specified in the input string 
    (NCS inference, undocumented in xarray).
    '''
    for pattern in _PATTERNS:
        match = re.match(pattern, datetime_string)
        if match:
            return match.groupdict()
    raise ValueError(
        f"no ISO-8601 or cftime-string-like match for string: {datetime_string}"
    )

# borrowed from xarray
def _parse_iso8601_with_reso(date_type, timestr):
    '''
    Parses an iso8061 datestring, and returns a cftime instance
    (of date_type) and a specification of the resolution of
    the date string (i.e. specified down to year, month, day...)

    NCS inference - xarray version undocumented.
    '''
    if cftime is None:
        raise ModuleNotFoundError("No module named 'cftime'")

    default = date_type(1, 1, 1)
    result = parse_iso8601_like(timestr)
    replace = {}

    for attr in ["year", "month", "day", "hour", "minute", "second"]:
        value = result.get(attr, None)
        if value is not None:
            # Note ISO8601 conventions allow for fractional seconds.
            # TODO: Consider adding support for sub-second resolution?
            replace[attr] = int(value)
            resolution = attr
    return default.replace(**replace), resolution

def _parsed_string_to_bounds(date_type, resolution, parsed):
    """Generalization of
    pandas.tseries.index.DatetimeIndex._parsed_string_to_bounds
    for use with non-standard calendars and cftime.datetime
    objects.
    """
    if resolution == "year":
        return (
            date_type(parsed.year, 1, 1),
            date_type(parsed.year + 1, 1, 1) - timedelta(microseconds=1),
        )
    elif resolution == "month":
        if parsed.month == 12:
            end = date_type(parsed.year + 1, 1, 1) - timedelta(microseconds=1)
        else:
            end = date_type(parsed.year, parsed.month + 1, 1) - timedelta(
                microseconds=1
            )
        return date_type(parsed.year, parsed.month, 1), end
    elif resolution == "day":
        start = date_type(parsed.year, parsed.month, parsed.day)
        return start, start + timedelta(days=1, microseconds=-1)
    elif resolution == "hour":
        start = date_type(parsed.year, parsed.month, parsed.day, parsed.hour)
        return start, start + timedelta(hours=1, microseconds=-1)
    elif resolution == "minute":
        start = date_type(
            parsed.year, parsed.month, parsed.day, parsed.hour, parsed.minute
        )
        return start, start + timedelta(minutes=1, microseconds=-1)
    elif resolution == "second":
        start = date_type(
            parsed.year,
            parsed.month,
            parsed.day,
            parsed.hour,
            parsed.minute,
            parsed.second,
        )
        return start, start + timedelta(seconds=1, microseconds=-1)
    else:
        raise KeyError

def parse_frequency(freq):
    match = re.match(r"(\d+)?(\D+)", freq)
    if match:
        multiplier = int(match.group(1)) if match.group(1) else 1
        base_freq = match.group(2)
        return multiplier, base_freq
    else:
        raise ValueError(f"Frequency '{freq}' is not supported.")

# This is a hack, and better replaced with xarray logic
# just have to figure out which functions
def adjust_start_date(start, freq):
    _, base_freq = parse_frequency(freq)
    if base_freq == 'MS':  # Month Start
        return start.replace(day=1)
    elif base_freq == 'YS':  # Year Start
        return start.replace(month=1, day=1)
    elif base_freq == 'D':  # Day Start
        return start.replace(hour=0, minute=0, second=0)
    elif base_freq == 'H':  # Hour Start
        return start.replace(minute=0, second=0)
    elif base_freq == 'T':  # Minute Start
        return start.replace(second=0)
    elif base_freq == 'S':  # Second Start
        return start
    else:
        raise ValueError(f"Frequency '{base_freq}' is not supported.")

def main():
    # If you specify a segment start day >1 and chunk in MS,
    # then cftime_range will start at month +1, which is not
    # really desirable for us here, but somewhat logical.
    # One way to fix is to examine frequencies, and
    # truncate the dates to that resolution, for the purposes
    # of generating the chunk bounds
    # Ideally though, the first date would
    # be the actual start date, but subsequent ones would be 
    # the start of months (i.e. would run to clean month boundaries).
    args = {
        'run_start_time': '6000-01-05',
        'run_stop_time': '6009-12',
        'run_segment_start_time': '6000-01-01',
        'run_segment_stop_time': '6000-12-31',
        'model_chunk_size': '12MS',
        'model_internal_chunk_size': '12MS',
        'postproc_chunk_size': '12MS',
    }

    simulation_vars = SimulationTime(**args)
    print(simulation_vars.get_time_var('run_segment_start_time', 'day', '01d'))
    tvars  = simulation_vars._format_time_vars()
    import json
    print(json.dumps(tvars, indent=2))
    #print(f"Run start date: {simulation_vars.run_start_date}")
    #print(f"Run stop date: {simulation_vars.run_stop_date}")
    #print(f"Run segment start date: {simulation_vars.run_segment_start_date}")
    #print(f"Run segment stop date: {simulation_vars.run_segment_stop_date}")
    #print(f"Number of outer model chunks: {simulation_vars.number_of_model_chunks}")
    #print(f"Number of inner model chunks: {simulation_vars.number_of_model_inner_chunks}")
    #print(f"Number of postproc chunks: {simulation_vars.number_of_postproc_chunks}")
    #print("\n")
    #print(f"Run start day: {simulation_vars.run_segment_start_day}")
    #print(f"Run start month: {simulation_vars.run_segment_start_month}")
    #print(f"Run start year: {simulation_vars.run_segment_start_year}")
    #print(f"Run stop day: {simulation_vars.run_segment_stop_day}")
    #print(f"Run stop month: {simulation_vars.run_segment_stop_month}")
    #print(f"Run stop year: {simulation_vars.run_segment_stop_year}")
    #
    #print(f"Run segment start time: {simulation_vars.run_segment_start_time}")
    #print(f"Run segment stop time: {simulation_vars.run_segment_stop_time}")
    #print("\n")
    ##[print(d) for d in simulation_vars.model_outer_chunk_start_list]
    ##print("\n")
    #[print(d) for d in simulation_vars.model_inner_chunk_start_list]

if __name__ == "__main__":
    main()
