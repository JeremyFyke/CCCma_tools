#!/usr/bin/env python3
# from cylc work. This is just pasted here as a reference. The intention is not to maintain or keep
# it, but rather where useful borrow from in in the refactored time_manager/chunk_manager, etc.

import cftime
import dateutil.parser
import datetime
import argparse
import re

def get_job_time_vars(input_start_date : str, chunk_size : str = "1Y"):
    """
        Ingest the given start date in ISO datestring format and produce
        necessary downstream time variables
    """
    start_date      = cftime_from_iso(input_start_date) 
    stop_date       = start_date + chunk_delta(chunk_size) - datetime.timedelta(seconds = 1)
    restart_date    = start_date - datetime.timedelta(seconds = 1)
    output_date_file(start_date, stop_date, restart_date)
    output_date_file(start_date, stop_date, restart_date, variable_prefix = "chunk", output_filename = "chunk_time_params")

def cftime_from_iso(start_date : str) -> cftime.datetime:
    """
        Take in a iso date string and cftime datetime object

    """
    date_datetime_obj = dateutil.parser.isoparse(start_date)
    date_dict = {   "year"  : date_datetime_obj.year,
                    "month" : date_datetime_obj.month,
                    "day"   : date_datetime_obj.day,
                    "hour"  : date_datetime_obj.hour,
                    "minute": date_datetime_obj.minute,
                    "second": date_datetime_obj.second }
    return cftime.datetime(**date_dict, calendar = "365_day")

def chunk_delta(chunk_size : str) -> datetime.timedelta:
    """
        Take in a string of the format:
            nY -> n years
            nM -> n months  NOT YET SUPPORTED
            nD -> n days
            nH -> n hours
            nm -> n minutes
            ns -> n seconds
        and produce a suitable datetime.timedelta object
    """
    number_of_time_units_format = r'[0-9]+'
    unit_format = r'[YMDHms]'
    expected_format = r'\b[0-9]+[YMDHms]\b'
    unit_pattern_map = { "Y": "years",
                         "M": None,     # not supported yet
                         "D": "days",
                         "H": "hours",
                         "m": "minutes",
                         "s": "seconds" }
    if re.match(expected_format, chunk_size):
        num_time_units = re.search(number_of_time_units_format, chunk_size).group(0)
        given_time_units = re.search(unit_format, chunk_size).group(0)
        time_units_long = unit_pattern_map.get(given_time_units, None)
        if time_units_long:
            if time_units_long == "years":
                # due to annoying limitation of datetime.timedelta, we need to define 
                #   years as n*365 days, where n is the number of years
                time_units_long = "days"
                num_time_units = int(num_time_units)*365
            delta_args = { time_units_long : int(num_time_units) }    
            time_delta = datetime.timedelta(**delta_args)
        else:
            raise Exception(f"{chunk_size} format is not yet supported!")
    else:
        raise Exception(f"Unsupported format --> {chunk_size} <--") 
    return time_delta

def output_date_file(start_date : cftime.datetime, stop_date : cftime.datetime, restart_date : cftime.datetime,
                        output_filename : str = "job_time_params", variable_prefix : str = "job",
                        export_vars : bool = True):
    """
        Take in job dates (as datetime objects) and produce a key/value pair file 
        of 
            ${variable_prefix}_start_time=YYYY-MM-DDTHH:mm:ss
            ${variable_prefix}_start_date=YYYY-MM-DD
            ${variable_prefix}_start_year=YYYY
            ...
            ${variable_prefix}_start_second=ss
            ${variable_prefix}_stop_time=YYYY-MM-DDTHH:mm:ss
            ${variable_prefix}_stop_date=YYYY-MM-DD
            ${variable_prefix}_stop_year=YYYY
            ...
            ${variable_prefix}_stop_second=ss
            ${variable_prefix}_restart_time=YYYY-MM-DDTHH:mm:ss
            ${variable_prefix}_restart_date=YYYY-MM-DD
            ${variable_prefix}_restart_year=YYYY
            ...
            ${variable_prefix}_restart_second=ss
    """

    date_info = {   
                    f"{variable_prefix}_start_time"     : start_date.isoformat(),
                    f"{variable_prefix}_start_date"     : start_date.strftime("%Y-%m-%d"),
                    f"{variable_prefix}_start_year"     : start_date.year,
                    f"{variable_prefix}_start_month"    : start_date.month,
                    f"{variable_prefix}_start_day"      : start_date.day,
                    f"{variable_prefix}_start_hour"     : start_date.hour,
                    f"{variable_prefix}_start_minute"   : start_date.minute,
                    f"{variable_prefix}_start_second"   : start_date.second,
                    f"{variable_prefix}_stop_time"      : stop_date.isoformat(),
                    f"{variable_prefix}_stop_date"      : stop_date.strftime("%Y-%m-%d"),
                    f"{variable_prefix}_stop_year"      : stop_date.year,
                    f"{variable_prefix}_stop_month"     : stop_date.month,
                    f"{variable_prefix}_stop_day"       : stop_date.day,
                    f"{variable_prefix}_stop_hour"      : stop_date.hour,
                    f"{variable_prefix}_stop_minute"    : stop_date.minute,
                    f"{variable_prefix}_stop_second"    : stop_date.second,
                    f"{variable_prefix}_restart_time"   : restart_date.isoformat(),
                    f"{variable_prefix}_restart_date"   : restart_date.strftime("%Y-%m-%d"),
                    f"{variable_prefix}_restart_year"   : restart_date.year,
                    f"{variable_prefix}_restart_month"  : restart_date.month,
                    f"{variable_prefix}_restart_day"    : restart_date.day,
                    f"{variable_prefix}_restart_hour"   : restart_date.hour,
                    f"{variable_prefix}_restart_minute" : restart_date.minute,
                    f"{variable_prefix}_restart_second" : restart_date.second
                }

    with open(output_filename, 'w') as f:
        for key, value in date_info.items():
            var_def_line=f'{key}={value}\n'
            if export_vars:
                var_def_line=f'export {var_def_line}'
            f.write(var_def_line)

def parse_args():
    cli = argparse.ArgumentParser()
    cli.add_argument("input_start_date", action = "store",
                        help = "start date of job in question, represented as a ISO date string")
    cli.add_argument("chunk_size", action = "store", default = "1Y",
                        help = "Amount of time included in single chunk")
    args = vars(cli.parse_args())
    return args

if __name__ == "__main__":
    args = parse_args()
    get_job_time_vars(**args) 
