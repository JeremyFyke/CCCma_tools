# time snippets that can repalce xarray depdency in imsi/time_manager
# The use of xarray is a very heavy dependency, plus it does not really respect iso8061 (not T)
# The main thing we use there is a datetime index. So the below is the framework for 
# replacing some of that.
# NCS Oct 2024

import cftime
#import isodate
from datetime import timedelta
from imsi.tools.time_manager import cftime_utils 


# Define a start time using cftime in the "noleap" calendar
# start_time = cftime.DatetimeNoLeap(2000, 1, 1, 0, 0, 0)

# Parse the ISO 8601 duration (using the isodate library)
#duration = isodate.parse_duration('P1Y2M10DT2H30M')

# Manually add the duration to the start time
# In this case, you may need to add each component manually since `cftime` doesn't directly support timedelta
# end_time = start_time + duration


def time_interval_generator(start_time, duration):
    """
    Generator that yields cftime objects, starting from `start_time`, and
    increments by `duration` each time it's called.
    
    :param start_time: A cftime object representing the starting time
    :param duration: A timedelta-like object (year, month, day, etc.) to be added on each iteration
    """
    current_time = start_time
    
    while True:
        # Yield the current time
        yield current_time
        
        # Add the duration to the current time
        current_time = current_time + duration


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

# Example Usage
# start_time = cftime.DatetimeNoLeap(2000, 1, 1, 0, 0, 0)
# duration = timedelta(days=10)  # 10-day interval

# # Create the generator
# time_gen = time_interval_generator(start_time, duration)

# # Get the first 3 end times
# print(next(time_gen))  # First end time
# print(next(time_gen))  # Second end time
# print(next(time_gen))  # Third end time

# import cftime

def generate_time_index(start_time, duration, end_time=None, periods=None, alt=False):
    """
    Generate a list of cftime objects starting from `start_time`, spaced by `duration`.
    Either specify `end_time` to stop the index at a certain time, or specify `periods`
    to generate a fixed number of times.
    
    :param start_time: A cftime object representing the starting time
    :param duration: A timedelta-like object (days, months, etc.) representing the spacing between times
    :param end_time: Optional cftime object representing the end time (if `periods` is not used)
    :param periods: Optional integer specifying the number of times to generate (if `end_time` is not used)
    :return: List of cftime objects representing the time index
    """
    time_index = []

    adjusted_start = cftime_utils.adjust_start_date(start_time, duration)
    if alt == True:
        time_gen = time_interval_generator_alt(adjusted_start, duration)
    else:
        time_gen = time_interval_generator(start_time, duration)

    if periods is not None:
        # Generate exactly 'periods' number of times
        for _ in range(periods):
            time_index.append(next(time_gen))
        end_time_tmp = next(time_gen) - timedelta(seconds=1)
    elif end_time is not None:
        # Generate times until the end_time is reached
        for current_time in time_gen:
            print(current_time, end_time)
            if current_time > end_time:
                break
            time_index.append(current_time)
        end_time_tmp = end_time
    else:
        raise ValueError("Either 'end_time' or 'periods' must be specified.")
    
    #dirty trick! need to think about how to do this more carefully
    time_index[0] = start_time

    #generate stop times, stupid method v1.0
    stop_times = []
    for itime in range(1,len(time_index)):
        stop_times.append(time_index[itime] - timedelta(seconds=1))
    stop_times.append(end_time_tmp)

    return time_index, stop_times

# Example Usage 1: Using end_time
# start_time = cftime.DatetimeNoLeap(2000, 1, 1, 0, 0, 0)
# end_time = cftime.DatetimeNoLeap(2000, 2, 1, 0, 0, 0)
# duration = timedelta(days=10)

# time_index = generate_time_index(start_time, duration, end_time=end_time)

# print("Time index using end_time:")
# for time in time_index:
#     print(time)

# # Example Usage 2: Using periods
# start_time = cftime.DatetimeNoLeap(2000, 1, 1, 0, 0, 0)
# duration = timedelta(days=10)
# periods = 5

# time_index = generate_time_index(start_time, duration, periods=periods)

# print("\nTime index using periods:")
# for time in time_index:
#     print(time)
