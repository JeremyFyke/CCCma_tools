#!/bin/bash
#   This callcp.sh script steps through a yearly chunk of all tables, as laid out by the 
#   variables below. The output is automatically stored on the RUNPATH of the user account
#   running the gitlab runner.
#
#   Clint Seinen - 2019-03-11

# define vars to be insert in the extracted callcp script
runid='rc3.1-his01'
user='cpd103'
chunk='2014_2014'
vtabdir=$NCCONV_DIR/tables/variable_tables
outpath=$RUNPATH/pycmor_nightly_build
version='nightly-build'
tabgrp1='3hr 6hrLev 6hrPlev 6hrPlevPt AERday AERhr AERmon AERmonZ Amon CF3hr CFday CFmon CFsubhr E1hr E3hr E3hrPt Eday'
tabgrp2='EdayZ Efx Emon EmonZ Eyr IfxAnt IfxGre ImonAnt ImonGre LImon Lmon Oclim Oday Ofx Omon Oyr SIday SImon day fx'

# Set up additional environment considerations
. /home/$user/PRODUCTION/$runid/env_setup_file
export DATAPATH_DB=/space/hall${HALLN}/sitestore/eccc/crd/ccrn/users/$user/$runid/datapath_local.db:/space/hall${HALLN}/sitestore/eccc/crd/ppp_data/database_dir/datapath_ppp${HALLN}.db

pycmor.py --check_deltas --no_exclusions -L -r $runid -t "$tabgrp1" -d $vtabdir -k $chunk -o $outpath -v $version >> tabgrp1.log 2>&1
pycmor.py --check_deltas --update_hashes --no_exclusions -L -r $runid -t "$tabgrp2" -d $vtabdir -k $chunk -o $outpath -v $version >> tabgrp2.log 2>&1
