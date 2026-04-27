#!/usr/bin/env python
""" Driver program for converting CCCma data to CMORized NetCDF
    
    Parses command line args, and call table_utils / nmor to do 
    netCDF conversion.

    Use python pycmor.py -h for more help.
"""
import argparse
import traceback
import resource
import table_utils as tu
import answer_checks as ac

# Add command line arguements
parser = argparse.ArgumentParser()

# The following arguments specify information about the model run being converted.
# This includes the unique string identifier for the model run (runid), the time period of the run being
# converted (chunk), and the diagnostic pipeline that produced the time series files to be CMORized.
# Generally this is internal CCCma information, not specific to an externally-defined project (like CMIP).
parser.add_argument("-r", "--runid",    type=str,      
                        help="The runid to CMORize")
parser.add_argument("-u", "--user",     type=str,
                        help=("What user ID was used to run the simulation. Used to determine model hash." +
                              " Defaults to the pycmor user."), default=None)
parser.add_argument("-k", "--chunk",    type=str, 
                        help="Time chunk, yyyy_yyyy or yyyymm_yyyymm format")
parser.add_argument("-d", "--diagnostics", type=str, default='CanDIAG',
                        help="Diagnostics pipeline that produced the time series input files used by pycmor")
parser.add_argument("-m", "--nemo_mesh_file", type=str,
                        help="NEMO mesh mask file - defaults to sc_{runid}_{chunk}_mesh_mask.nc")
parser.add_argument("-g", "--nemo_domain_file", type=str,
                        help="NEMO domain/coordinates file - defaults to sc_{runid}_{chunk}_domain_cfg.nc")

# The following arguments give project-specific information about the data that is being CMORized.
# Three flavours of this information are required:
#   1. Specify the project (CMIP6, CMIP7, ...).
#   2. The experiments table (--exptable) maps a runid (CCCma's internal run identifer) to the metadata
#      values (global attributes in the output netcdf file) that identify the run in terms of the project's
#      vocabulary.
#      ---> Example: CMIP identifies a model by its source_id metadata parameter (e.g. source_id = "CanESM5"),
#           so the experiments table specifies the source_id for a given runid.
#   3. Specify the variables to be converted. They are specified using the project's naming for them,
#      (rather than by CCCma internal names; mapping from project-specific variable names to CCCma names is
#      done internally in ncconv by its "CCCma tables").
#      --> Example 1: In CMIP6, specifying a CCCma table name (e.g. Amon) plus a variable name (e.g. tas)
#          uniquely identifies a single variable to CMORize. Passing just the table name to pycmor tells it
#          to convert all the variables in the table. Note that CCCma table names are synonomous with 
#          CMOR table names in CMIP6.
#      --> Example 2: In CMIP7, CCCma table name is no longer synonomous with CMOR table name, but now 
#          also contains the frequency and region, in the following pattern: {cmortable}_{frequency}_{region}.
#          The name is split into cmortable, frequency, and region vars before passing to convert_table. 
#          Depending on how flexible we need to be, it may be more advisable to change to having convert_table
#          read the frequency and region from the CCCma tabls. 
#      The punchline is: specify all the input arguments needed to identify the variables you want converted,
#      for the project you're converting them for.
parser.add_argument("-p", "--project",  type=str,
                        help="Project name (used to identify json tables containing conversion info for the project and model version)")
parser.add_argument('--usertable', type=str,
                        help="Name of the user table file.")
parser.add_argument("--exptable", type=str, default='cmip6_experiments/cmip6_experiment.txt',
                        help="path to experiment table, which identifies the model run using metadata defined by the project \
                            (e.g. source_id, experiment_id); defaults to cmip6_experiments/cmip6_experiment.txt")
parser.add_argument("-t", "--cccmatables",  type=str,
                        help="A whitespace separated list of the CCCma table(s) to process (e.g. Omon). \
                              Note that specification of CCCma tables has replaced CMOR tables in pycmor. \
                              In CMIP6, the two are the same, while in CMIP7, the CCCma table names add \
                              the frequency and region: {cccmatable} = {cmortable}_{frequency}_{region}")
parser.add_argument("-c", "--cmorvars", type=str,
                        help=("A whitespace separated list of the CMOR variables to process (e.g. 'tos thetao'). "+
                              "If used with '-t', each var is searched for in each table, and a warning is "+
                              "printed if the var isn't found in at least ONE table"))

# These arguments are also related to the project, specifically to versioning and publication of datasets.
# Here "production" refers to producing data for official publication / public dissemination (e.g., on ESGF).
parser.add_argument("--prod", action='store_true', default=False, 
                        help=("make pycmor run conversion if 'production' mode. As of 2019-03-04, this only controls the presence "+
                              " a disclaimer in the resulting meta data."))
parser.add_argument('--test_compliance', action='store_true', default=False, 
                        help=('make pycmor test each successfully converted file for ESGF compliance. ' +
                              'Note: This significantly slows down the conversion process if used'))
parser.add_argument("-v", "--default_version", type=str, default='default_version',
                        help="Final component of output path, indicating the version of the data")
parser.add_argument("-n", "--new_version", type=str, default='',
                        help="Alternate version string to use for retracted variables")

# The rest of the arguments affect various technical aspects of conversion such as logfiles, netcdf
# compression (deflatelevel), continuous integration (checking results), etc.
parser.add_argument("-L", "--cmorvarlogs",
                        help="Activates individual variable logs for CMOR output",
                        dest='use_cmorvar_logs', action='store_true', default=False)
parser.add_argument("-o", "--outpath", type=str, default='output',
                        help="Output dir for CMORized netcdf files (if given, overrides 'outpath' in cccma_user_input.json)")
parser.add_argument('--deflatelevel', type=int, default=1, help="deflatelevel for CMORized netCDF files.")
parser.add_argument('--no_exclusions', action='store_true', default=False,
                        help=('make pycmor ignore ALL exclusion flags for this conversion, attempting to convert all the data it can.'+
                              ' This is useful when wanting to test full conversion capabilities.'))
parser.add_argument('--check_deltas', action='store_true', default=False,
                        help=('calculate array checksums for the converted files and compare them to those stored in '+
                              'bin/pycmor/continuous_integration/nightly_builds, throwing an error if a published vars hash has changed. '+
                              'Regardless if hashes change or not, using this flag creates a var_hashes.json file in the '+
                              'working directory. See --append_hashes if you wish to append to this file instead of creating '+
                              'a new one.'))
parser.add_argument('--update_hashes', action='store_true', default=False,
                        help=('if --check_deltas is used in conjunction with this flag, when writing the var_hashes.json file '+
                              'pycmor will update it, instead of creating a clean one.'))

args = parser.parse_args()

# check flags
if args.update_hashes and not args.check_deltas:
    print("Warning: '--update_hashes' must be used in conjunction with '--check_deltas'. Ignoring flag...")
if args.no_exclusions:
    print("Ignoring all exclusion clauses in variable/experiment tables")
if args.prod:
    print("Producion mode on! Checking for uncommitted changes in the working repo.")
    tu.check_repo()

# Split the space-separated cmor table and variable input strings into lists
cccmatables_list = args.cccmatables.split(' ')
cmorvars_list = args.cmorvars.split(' ') if args.cmorvars else None

# Set model hash for this conversion
print("Setting model hash")
model_hash = tu.get_model_hash(args.runid, run_user=args.user, production=args.prod)

# For each cmor table, parse the associated CCCma variable table and call the conversion scripts.
print("Beginning conversions on {}".format(" ".join(cccmatables_list)))
for cccmatable in cccmatables_list:

    if args.project == 'CMIP7':
        cccmatable_splt = cccmatable.split('_')
        cmortable = cccmatable_splt[0]
        frequency = cccmatable_splt[1]
        region = cccmatable_splt[2]
    else:
        cmortable = cccmatable
        frequency = None
        region = None

    print("Processing CMOR table: {}".format(cmortable)) 
    print("         at frequency: {}".format(frequency)) 
    print("           for region: {}".format(region)) 

    try: 
        tu.convert_table(
            runid=args.runid,
            cmor_table=cmortable,
            project=args.project,
            chunk=args.chunk,
            cmorvars=cmorvars_list,
            frequency=frequency,
            region=region, 
            model_hash=model_hash,
            nemo_mesh_mask_file=args.nemo_mesh_file,
            nemo_domain_file=args.nemo_domain_file,
            use_cmorvar_logfile=args.use_cmorvar_logs,
            check_deltas=args.check_deltas,
            test_compliance=args.test_compliance,
            production=args.prod,
            outpath=args.outpath,
            default_version=args.default_version,
            new_version=args.new_version,
            no_exclusions=args.no_exclusions,
            exptable=args.exptable,
            usertable=args.usertable,
            deflate=args.deflatelevel,
            diagnostics=args.diagnostics
        )
        print("Completed CMOR table: {}".format(cmortable))
    except Exception:
        print("Exception occured when converting variable table {} \n Error output:".format(cmortable))
        print(traceback.format_exc())
        print("skipping {}".format(cmortable))
        continue
    
    # output memory information
    pycmor_mem_usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    subprc_mem_usage = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    print("\nCurrent pycmor RAM usage, after table {} = {} kb".format(cmortable,pycmor_mem_usage))
    print("Current subproc RAM usage, after table {} = {} kb\n".format(cmortable,subprc_mem_usage))

# if user gave a list of variables, check that they were all found in at least one of the requested CMOR tables
if cmorvars_list:
    for var in cmorvars_list:
        if var not in tu.user_req_vars_in_tables:
            print("\nWarning.. user requested var '{}' not found in any of the requested tables \
                  ({})".format(var," ".join(cccmatables_list)))

# dump calculated variable hash to json file
if args.check_deltas:
    ac.write_answers(tu.var_hashes, update_hashes=args.update_hashes)
