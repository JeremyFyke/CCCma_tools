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
#vtabdir='../tables/variable_tables'
# NCCONV_DIR is set in config-pycmor. By using it in the vtabdir path, we can just change NCCONV_DIR in config-pycmor
# to a full path and then run the software from any dir. E.g. software can be in user's home dir but can run it on sitestore.
vtabdir=$NCCONV_DIR/tables/variable_tables

# Time chunk to process
chunk='5201_5201'

# Set up the environement for this runid 
. /home/$user/PRODUCTION/$runid/env_setup_file

# Define the (normally) local run DATABASE which contains the files
export DATAPATH_DB=/space/hall2/sitestore/eccc/crd/ccrn/users/$user/$runid/datapath_local.db:/space/hall2/sitestore/eccc/crd/ppp_data/database_dir/datapath_ppp2.db
echo DATAPATH_DB=$DATAPATH_DB

# Specify output path (this will contain the directory structure and output netcdf files produced by CMOR)
outpath='output'
#outpath=/space/hall2/sitestore/eccc/crd/ccrn/users/rja001/netcdf_conversion/$CMOR_WRK_DIR/output

cmor_table='Amon'
#pycmor.py -L -r $runid -t $cmor_table -d $vtabdir -k $chunk -c 'tas'
pycmor.py -L -r $runid -t $cmor_table -d $vtabdir -k $chunk -o $outpath -c 'tas pr'

cmor_table='Omon'
#pycmor.py -L -r $runid -t $cmor_table -d $vtabdir -k $chunk -c 'thetao uo vo obvfsq'
pycmor.py -L -r $runid -t $cmor_table -d $vtabdir -k $chunk -o $outpath -c 'thetao uo vo obvfsq'



# cmor tables organized by frequency of output
cmor_tables_subhr='         CFsubhr Esubhr'
cmor_tables_1hr='           AERhr E1hr'
cmor_tables_1hrClimMon='    E1hrClimMon'
cmor_tables_3hr='           3hr CF3hr E3hr E3hrPt'
cmor_tables_6hr='           6hrLev 6hrPlev 6hrPlevPt E6hrZ'

cmor_tables_day='           AERday CFday day Eday EdayZ Oday SIday'

cmor_tables_mon='           AERmon AERmonZ Amon CFmon Emon EmonZ ImonAnt ImonGre LImon Lmon Omon SImon'
cmor_tables_monClim='       Oclim'

cmor_tables_yr='            Eyr IyrAnt IyrGre Oyr'

cmor_tables_decadal='       Odec'

cmor_tables_fx='            AERfx Efx fx IfxAnt IfxGre Ofx'

# for sub-daily, all tables are atmos
atmos_tables_day='AERday CFday day Eday EdayZ'
atmos_tables_mon='AERmon AERmonZ Amon CFmon Emon EmonZ LImon Lmon'
atmos_tables_yr='Eyr'

for cmor_table in $atmos_tables_mon
do
  echo $cmor_table 
  #pycmor.py -L -r $runid -t $cmor_table -d $vtabdir -k $chunk -o $outpath
done

