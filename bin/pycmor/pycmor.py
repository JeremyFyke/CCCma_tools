""" Driver program for converting CCCma data to CMORized NetCDF
    
    Parses command line args, and call table_utils / nmor to do 
    netCDF conversion.

    Use python pycmor.py -h for more help.

    NCS, 12/2018

    TODO:
    ------

    - Check the timeseries path exists

    - Load the spreadsheet, check that the provided table names are valid and 
    appear with values in the sheet

    -Check that the provided cmorvars are valid and exist in at least one of the tables.
"""
import argparse
import table_utils as tu

# Add command line arguements
parser = argparse.ArgumentParser()
parser.add_argument("-r", "--runid", type=str, help="The runid to CMORize")
parser.add_argument("-t", "--ctables", type=str, help="A whitespace separated list of the CMOR table(s) to process (e.g. Omon)")
parser.add_argument("-c", "--cmorvars", type=str, help="A whitespace separated list of the CMOR variables to process (e.g. 'tos thetao')") 
parser.add_argument("-p", "--tspath", type=str, help="Fullpath to timeseries file location")
parser.add_argument("-g", "--gridpath", type=str, help="Fullpath to grid file location")
parser.add_argument("-s", "--spreadsheet", type=str, help="The CCCma variable table spreadsheet to use")
args = parser.parse_args()

# Split the space-separated cmor table and variable input strings into lists
ctable_list = args.ctables.split(' ')
cvars_list = args.cmorvars.split(' ') if args.cmorvars else None

# For each cmor table, parse the associated CCCma variable table and call the conversion scripts.
for tab in ctable_list:
    print tab
    wb, tabrows = tu.parse_varsheet(args.spreadsheet, tab)
    tu.convert_table(tabrows, args.runid, tab, args.tspath, args.gridpath, cvars_list)
