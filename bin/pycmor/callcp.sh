#!/bin/bash
# This is a simple shell script which calls the pycmor interface with some basic options.
# For more options and info see python pycmor.py -h
#
# NCS 12/2018

# The runid of the run being converted
runid='rc2-hist'

# Name of the downloaded CCCma variable table spreadsheet. Modify as appropriate.
filename='output_variables_piControl_priority123_dreq01.00.27_15Nov2018.xlsx'

# This is the location of the timeseries data on disk.
datapath='/space/hall2/sitestore/eccc/crd/ccrn/users/cpd103/rc2-hist/data/retrieve_ocean_1980_2014/'
# Path to the NEMO grid
gridpath='/space/hall2/sitestore/eccc/crd/ccrn/users/cpd103/rc2-hist/data/mc_rc2-hist-002_2014_m01_mesh_mask.nc'

# Define the table, and call the pycmor module with python, send stdout/err to a logfile
cmor_table='SImon'
python pycmor.py -r $runid -t $cmor_table -p $datapath -s $filename -g $gridpath > cmor-${cmor_table}.log 2>&1

# Other tables tested:

#cmor_table='SIday'
#python pycmor.py -r $runid -t $cmor_table -p $datapath -s $filename > cmor-${cmor_table}.log 2>&1
#cmor_table='Omon'
#python pycmor.py -r $runid -t $cmor_table -p $datapath -s $filename > cmor-${cmor_table}.log 2>&1
#cmor_table='Oday'
#python pycmor.py -r $runid -t $cmor_table -p $datapath -s $filename > cmor-${cmor_table}.log 2>&1
#cmor_table='Oyr'
#python pycmor.py -r $runid -t $cmor_table -p $datapath -s $filename > cmor-${cmor_table}.log 2>&1
#-c 'siconc simass' 
