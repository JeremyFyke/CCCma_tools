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
vtabdir='../tables/variable_tables'

# Time chunk to process
chunk='5201_5201'

# Define the (normally) local run DATABASE which contains the files
export DATAPATH_DB=/space/hall2/sitestore/eccc/crd/ccrn/users/$user/$runid/datapath_local.db:/space/hall2/sitestore/eccc/crd/ppp_data/database_dir/datapath_ppp2.db
echo DATAPATH_DB=$DATAPATH_DB

cmor_table='Amon'
pycmor.py -L -r $runid -t $cmor_table -d $vtabdir -k $chunk -c 'tas'
cmor_table='Omon'
pycmor.py -L -r $runid -t $cmor_table -d $vtabdir -k $chunk -c 'thetao uo vo obvfsq'


