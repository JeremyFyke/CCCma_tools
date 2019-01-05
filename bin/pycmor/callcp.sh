#!/bin/bash
# This is a simple shell script which calls the pycmor interface with some basic options.
# For more options and info see python pycmor.py -h
#
# NCS 12/2018

# The runid of the run being converted
runid='rc3-pictrl'

# The user who did the run (not necessarily the same as the user doing the netcdf conversion)
user='cpd103'

. /home/$user/PRODUCTION/$runid/env_setup_file
export DATAPATH_DB=/space//hall2/sitestore/eccc/crd/ccrn/users/$user/$runid/datapath_local.db
echo DATAPATH_DB=$DATAPATH_DB

# Name of directory containing the variable tables 
vtabdir='../ncconv/tables/variable_tables'

# This is the location of the timeseries data on disk.
datapath='/space/hall2/sitestore/eccc/crd/ccrn/users/cpd103/rc3-pictrl/data/'

# Time chunk to process
chunk='5101_5200'

# Define the table, and call the pycmor module with python, send stdout/err to a logfile


# OCEAN example for 1 variable
#cmor_table='Omon'
#pycmor.py -r $runid -t $cmor_table -p $datapath -d $vtabdir -k $chunk -c 'thetao'

# AGCM example for 1 variable
cmor_table='Amon'
pycmor.py -r $runid -t $cmor_table -p $datapath -d $vtabdir -k $chunk -c 'tas'



# older examples
#> cmor-${cmor_table}.log 2>&1

# Other tables tested:

#cmor_table='SIday'
#python pycmor.py -r $runid -t $cmor_table -p $datapath -d $vtabdir > cmor-${cmor_table}.log 2>&1
#cmor_table='Omon'
#python pycmor.py -r $runid -t $cmor_table -p $datapath -d $vtabdir > cmor-${cmor_table}.log 2>&1
#cmor_table='Oday'
#python pycmor.py -r $runid -t $cmor_table -p $datapath -d $vtabdir > cmor-${cmor_table}.log 2>&1
#cmor_table='Oyr'
#python pycmor.py -r $runid -t $cmor_table -p $datapath -d $vtabdir > cmor-${cmor_table}.log 2>&1
#-c 'siconc simass' 
