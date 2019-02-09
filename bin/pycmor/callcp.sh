#!/bin/bash
# This is a simple shell script which calls the pycmor interface with some basic options.
# For more options and info see python pycmor.py -h
#
# NCS 12/2018

# The runid of the run being converted
runid='rc3.1-pictrl'

# The user who did the run (not necessarily the same as the user doing the netcdf conversion)
user='cpd103'

# Name of directory containing the variable tables 
#   - NCCONV_DIR is set in config-pycmor. 
vtabdir=$NCCONV_DIR/tables/variable_tables

# Time chunk to process
chunk='5201_5201'

# Set up the environement for this runid 
. /home/$user/PRODUCTION/$runid/env_setup_file

# Define the (normally) local run DATABASE which contains the files
export DATAPATH_DB=/space/hall2/sitestore/eccc/crd/ccrn/users/$user/$runid/datapath_local.db:/space/hall2/sitestore/eccc/crd/ppp_data/database_dir/datapath_ppp2.db
echo DATAPATH_DB=$DATAPATH_DB

# Specify output path (this will contain the directory structure and output netcdf files produced by CMOR)
outpath='.'

# Specify output version (final component of the variable-specific output path):
version='version'

cmor_table='Amon'
pycmor.py -L -r $runid -t $cmor_table -d $vtabdir -k $chunk -o $outpath -v $version -c 'tas pr'

cmor_table='Omon'
pycmor.py -L -r $runid -t $cmor_table -d $vtabdir -k $chunk -o $outpath -v $version -c 'thetao uo vo obvfsq'
