#!/bin/bash
# This is a simple shell script which calls the pycmor interface with some basic options.
# For more options and info see python pycmor.py -h
#
# NCS 12/2018

# make sure path_export.sh has been sourced
bail(){
echo " *** ERROR *** $1"
exit 1
}
[ -z "$NCCONV_DIR" ] && bail 'variable NCCONV not set.. be sure to source path_export.sh'
[ -z "$HALLN" ] && bail 'variable HALLN not set.. be sure to source path_export.sh'
which pycmor.py > /dev/null 2>&1 || bail 'pycmor.py not on your $PATH variable... source path_export.sh and try again'

# define conversion vars
runid='rc3.1-pictrl'                        # The runid of the run being converted
user='cpd103'                               # The user who did the run (not necessarily the same as the user doing the netcdf conversion)
vtabdir=$NCCONV_DIR/tables/variable_tables  # Name of directory containing the variable tables 
chunk='5201_5201'                           # Time chunk to process
outpath='.'                                 # output location

# Set up additional environment considerations
. /home/$user/PRODUCTION/$runid/env_setup_file
export DATAPATH_DB=/space/hall${HALLN}/sitestore/eccc/crd/ccrn/users/$user/$runid/datapath_local.db:/space/hall${HALLN}/sitestore/eccc/crd/ppp_data/database_dir/datapath_ppp${HALLN}.db

# Specify output path (this will contain the directory structure and output netcdf files produced by CMOR)
outpath='.'

# Specify output version (final component of the variable-specific output path):
version='version'

cmor_table='Amon'
pycmor.py -L -r $runid -t $cmor_table -d $vtabdir -k $chunk -o $outpath -v $version -c 'tas pr'

cmor_table='Omon'
pycmor.py -L -r $runid -t $cmor_table -d $vtabdir -k $chunk -o $outpath -v $version -c 'thetao uo vo obvfsq'
