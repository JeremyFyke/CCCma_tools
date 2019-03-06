#!/usr/bin/env python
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
import argparse, traceback
import table_utils as tu
import sys

# Add command line arguements
parser = argparse.ArgumentParser()
parser.add_argument("-r", "--runid",    type=str,      
                        help="The runid to CMORize")
parser.add_argument("-t", "--ctables",  type=str,    
                        help="A whitespace separated list of the CMOR table(s) to process (e.g. Omon)")
parser.add_argument("-c", "--cmorvars", type=str, 
                        help=("A whitespace separated list of the CMOR variables to process (e.g. 'tos thetao'). "+
                              "If used with '-t', each var is searched for in each table, and a warning is "+
                              "printed if the var isn't found in at least ONE table")) 
parser.add_argument("-d", "--vtabdir",  type=str, 
                        help="Fullpath to variable json tables")
parser.add_argument("-k", "--chunk",    type=str, 
                        help="Time chunk, yyyy_yyyy")
parser.add_argument("-m", "--nemo_mesh_file", type=str, 
                        help="NEMO mesh mask file",default='nemo_mesh_mask_rc3.nc')
parser.add_argument("-L", "--cmorvarlogs", 
                        help="Activates individual variable logs for CMOR output",
                        dest='use_cmorvar_logs', action='store_true', default=False)
parser.add_argument("-o", "--outpath", type=str, 
                        help="Output dir for CMORized netcdf files (if given, overrides 'outpath' in cccma_user_input.json)", default='output')
parser.add_argument("-v", "--version", type=str, 
                        help="Final component of output path, indicating the version of the data", default='version')
parser.add_argument("--prod", action='store_true', default=False, 
                        help=("make pycmor run conversion if 'production' mode. As of 2019-03-04, this only controls the presence "+
                              " a disclaimer in the resulting meta data."))
parser.add_argument('--test_compliance', action='store_true', default=False, 
                        help='make pycmor test each successfully converted file for ESGF compliance. Note: This significantly slows down the conversion process if used')
args = parser.parse_args()

# Split the space-separated cmor table and variable input strings into lists
ctable_list = args.ctables.split(' ')
cvars_list = args.cmorvars.split(' ') if args.cmorvars else None

# For each cmor table, parse the associated CCCma variable table and call the conversion scripts.
for tab in ctable_list:
    print("Processing CMOR table: {}".format(tab))
    try: 
        tab_dat = tu.get_vartab(args.vtabdir, tab)
        tu.convert_table(tab_dat, args.runid, tab, args.chunk,cvars_list, 
                            args.nemo_mesh_file, use_cmorvar_logfile=args.use_cmorvar_logs, 
                            test_compliance=args.test_compliance, production=args.prod,
                            outpath=args.outpath, version=args.version)
    except Exception as exc:
        print("Exception occured when extracting variable table for {} in {}\n Error output:".format(tab,args.vtabdir)) 
        print(traceback.format_exc())
        print("skipping {}".format(tab))
        continue

# if user gave a list of variables, check that they were all found in at least one of the requested CMOR tables
if cvars_list:
    for var in cvars_list:
        if var not in tu.user_req_vars_in_tables:
            print("\nWarning.. user requested var '{}' not found in any of the requested tables ({})".format(var," ".join(ctable_list)))
