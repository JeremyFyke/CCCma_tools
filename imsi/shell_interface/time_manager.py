import re
import cftime
from dateutil.relativedelta import relativedelta
from xarray.coding import cftime_offsets
#from xarray.coding.to_cftime_datetime import to_cftime_datetime

class SimulationTime:
    """
    A class to manage simulation time variables.

    Attributes:
        calendar: cftime calendar type to use for parsing dates
        run_start_time (cftime.datetime): Start time of the entire simulation.
        run_stop_time (cftime.datetime): Stop time of the entire simulation.
        run_segment_start_time (cftime.datetime): Start time for the current portion of the simulation.
        run_segment_stop_time (cftime.datetime): Stop time for the current portion of the simulation.
        model_chunk_size (relativedelta): Length of each model submission.
        model_internal_chunk_size (relativedelta): Length of internal chunking within each model submission.
        postproc_chunk_size (relativedelta): Length of the postprocessing jobs.
        config_var_file (str): File that contains the global time variables as key-value pairs.
    """

    def __init__(self, **kwargs):
        self.calendar = kwargs.get('calendar', 'noleap')
        self.cftime_class = self._get_cftime_class(self.calendar)

        self.run_start_time = self._parse_time(kwargs.get('run_start_time'))
        self.run_stop_time = self._parse_time(kwargs.get('run_stop_time'), date_type='end')
        self.run_segment_start_time = self._parse_time(kwargs.get('run_segment_start_time'))
        self.run_segment_stop_time = self._parse_time(kwargs.get('run_segment_stop_time'), date_type='end')
        
        self.model_chunk_size = kwargs.get('model_chunk_size')
        print(self.model_chunk_size)
        self.model_internal_chunk_size = kwargs.get('model_internal_chunk_size')
        self.postproc_chunk_size = kwargs.get('postproc_chunk_size')
        
        self.config_var_file = kwargs.get('config_var_file')
        
        #self._validate_chunk_sizes()
        self._generate_time_vars()

    # Almost certainly replacable with xarray.coding.to_cftime_datetime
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

        match = re.match(r"^(\d{1,4})(?::(\d{1,2})(?::(\d{1,2})(?::(\d{1,2}))?)?)?$", time_str)
        if not match:
            raise ValueError(f"Invalid time format: {time_str}")

        year = int(match.group(1))
        month = int(match.group(2)) if match.group(2) else (12 if date_type == 'end' else 1)

        if match.group(3):
            day = int(match.group(3))
        else:
            # Calculate the last day of the month for non-specified days
            last_day = self._get_last_day_of_month(year, month)
            day = last_day if date_type == 'end' else 1

        hour = int(match.group(4)) if match.group(4) else (23 if date_type == 'end' else 0)

        # Get the appropriate cftime class for the specified calendar
        return self.cftime_class(year, month, day, hour)

    def _parse_duration(self, duration_str, must_be_12_months=False):
        """
        Parse an ISO 8601 duration string in the format `P12M` and return a relativedelta object.

        Args:
            duration_str (str): The duration string to parse.
            must_be_12_months (bool): Whether the duration must be exactly 12 months.

        Returns:
            relativedelta: The parsed duration.
        """
        if not duration_str:
            raise ValueError("Duration string must be provided")
        
        match = re.match(r"^P(\d+)([YMD])$", duration_str)
        if not match:
            raise ValueError(f"Invalid duration format: {duration_str}")
        
        value = int(match.group(1))
        unit = match.group(2)

        if must_be_12_months and not (unit == 'M' and value == 12):
            raise ValueError("Postproc chunk size must be exactly 12 months")

        if unit == 'Y':
            return relativedelta(years=value)
        elif unit == 'M':
            return relativedelta(months=value)
        elif unit == 'D':
            return relativedelta(days=value)
        else:
            raise ValueError(f"Unsupported duration unit: {unit}")


    def _validate_chunk_sizes(self):
        """
        Validate that chunk sizes divide evenly.
        """
        model_chunk_months = self._get_total_months(self.model_chunk_size)
        model_internal_chunk_months = self._get_total_months(self.model_internal_chunk_size)
        postproc_chunk_months = self._get_total_months(self.postproc_chunk_size)
        
        if model_chunk_months % model_internal_chunk_months != 0:
            raise ValueError("Internal model chunk size doesn't divide evenly into the model job chunk size")

        if postproc_chunk_months % model_chunk_months != 0:
            raise ValueError("Model job chunk size doesn't divide evenly into the postprocessing chunk size")

    def _generate_time_vars(self):
        """
        Generate and set the simulation time variables.
        """
        self.run_start_date = self.run_start_time.strftime("%Y-%m-%d")
        self.run_stop_date = self.run_stop_time.strftime("%Y-%m-%d")
        self.run_segment_start_date = self.run_segment_start_time.strftime("%Y-%m-%d")
        self.run_segment_stop_date = self.run_segment_stop_time.strftime("%Y-%m-%d")
        
        self.run_start_year = self.run_start_time.year
        self.run_start_month = self.run_start_time.month
        self.run_start_day = self.run_start_time.day
        
        self.run_stop_year = self.run_stop_time.year
        self.run_stop_month = self.run_stop_time.month
        self.run_stop_day = self.run_stop_time.day
        
        self.run_segment_start_year = self.run_segment_start_time.year
        self.run_segment_start_month = self.run_segment_start_time.month
        self.run_segment_start_day = self.run_segment_start_time.day
        
        self.run_segment_stop_year = self.run_segment_stop_time.year
        self.run_segment_stop_month = self.run_segment_stop_time.month
        self.run_segment_stop_day = self.run_segment_stop_time.day
        
        self.number_of_model_chunks = self._get_number_of_chunks(self.run_segment_start_time, self.run_segment_stop_time, self.model_chunk_size)
        self.number_of_postproc_chunks = self._get_number_of_chunks(self.run_segment_start_time, self.run_segment_stop_time, self.postproc_chunk_size)


    def _get_number_of_chunks(self, start, end, duration):
        """
        Compute the number of steps to cover the time interval between start_time and end_time,
        using the given duration.

        Args:
            start (cftime.datetime): The starting time.
            end (cftime.datetime): The ending time.
            duration (str): The duration specifying the step size.

        Returns:
            int: The number of steps needed to cover the time interval.
        """
        if not isinstance(start, cftime.datetime) or not isinstance(end, cftime.datetime):
            raise TypeError("start_time and end_time must be cftime.datetime objects")
        offset = cftime_offsets.to_offset(duration)
        all_starts_times = list(cftime_offsets._generate_range(start, end, None, offset))
        nchunks = len(all_starts_times)
        return nchunks

    def _get_last_day_of_month(self, year, month):
        """
        Get the last day of the month for a specified month and year using cftime.

        Args:
            cftime_class (class): The cftime class to use (e.g., cftime.DatetimeNoLeap).
            year (int): The year.
            month (int): The month (1-12).

        Returns:
            int: The last day of the month.
        """
        # Handle December separately to avoid going into the next year
        if month == 12:
            next_month_year = year + 1
            next_month_month = 1
        else:
            next_month_year = year
            next_month_month = month + 1

        # Calculate the last day of the current month
        last_day = self.cftime_class(next_month_year, next_month_month, 1) - self.cftime_class(year, month, 1)
        last_day = last_day.days  # Convert timedelta to days

        return last_day

    def _get_cftime_class(self,calendar='noleap'):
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
        calendar_classes = {
            'noleap': cftime.DatetimeNoLeap,
            'gregorian': cftime.DatetimeGregorian,
            'julian': cftime.DatetimeJulian,
            'standard': cftime.DatetimeProlepticGregorian,
            '360_day': cftime.Datetime360Day,
            # Add other calendars as needed
        }

        cftime_class = calendar_classes.get(calendar.lower())
        if not cftime_class:
            raise ValueError(f"Unsupported calendar type: {calendar}")

        return cftime_class

def main():
    args = {
        'run_start_time': '6000:01',
        'run_stop_time': '6010:12',
        'run_segment_start_time': '6000:01',
        'run_segment_stop_time': '6010:12',
        'model_chunk_size': '12M',
        'model_internal_chunk_size': '12M',
        'postproc_chunk_size': '12M',
        'config_var_file': 'config.txt'
    }

    simulation_vars = SimulationTime(**args)

    print(f"Run start date: {simulation_vars.run_start_date}")
    print(f"Run stop date: {simulation_vars.run_stop_date}")
    print(f"Run segment start date: {simulation_vars.run_segment_start_date}")
    print(f"Run segment stop date: {simulation_vars.run_segment_stop_date}")
    print(f"Number of model chunks: {simulation_vars.number_of_model_chunks}")
    print(f"Number of postproc chunks: {simulation_vars.number_of_postproc_chunks}")

if __name__ == "__main__":
    main()
