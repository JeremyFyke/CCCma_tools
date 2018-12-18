#!/bin/bash

# Define some key variables
runid='rc2-hist'
# Name of the CCCma variable table spreadsheet
filename='output_variables_piControl_priority123_dreq01.00.27_15Nov2018__BACKUP_14Dec2018_23h47m49sUTC.xlsx'
# This is the location of the timeseries data.
datapath='/space/hall2/sitestore/eccc/crd/ccrn/users/cpd103/rc2-hist/data/retrieve_ocean_1980_2014/'
cmor_table='SImon'

python pycmor.py -r $runid -t $cmor_table -p $datapath -s $filename > cmor-${cmor_table}.log 2>&1

#-c 'siconc simass' 

