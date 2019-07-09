#!/bin/bash
#   This callcp.sh script steps through a yearly chunk of all tables, as laid out by the 
#   variables below. The output is automatically stored on the RUNPATH of the user account
#   running the gitlab runner.

# parse cmd line args and set other pertinent vars
runid=$1
chunk=$2
user=$3
vtabdir=$NCCONV_DIR/tables/variable_tables
outpath=$NB_STRG_DIR
version='nightly-build'
tabgrp1='3hr 6hrLev 6hrPlev 6hrPlevPt AERday AERhr AERmon AERmonZ Amon CF3hr CFday'
tabgrp2='CFmon CFsubhr E1hr E3hr E3hrPt Eday EdayZ Efx Emon EmonZ Eyr IfxAnt IfxGre'
tabgrp3='ImonAnt ImonGre LImon Lmon Oclim Oday Ofx Omon Oyr SIday SImon day fx'

# Set up additional environment considerations
export DATAPATH_DB=/space/hall${HALLN}/sitestore/eccc/crd/ccrn/users/$user/$runid/datapath_local.db:/space/hall${HALLN}/sitestore/eccc/crd/ppp_data/database_dir/datapath_ppp${HALLN}.db

pycmor.py $TABGRP_OPTS1 -r $runid -t "$tabgrp1" -d $vtabdir -k $chunk -o $outpath -v $version >> ${runid}_${chunk}_tabgrp1.log 2>&1
pycmor.py $TABGRP_OPTS2 -r $runid -t "$tabgrp2" -d $vtabdir -k $chunk -o $outpath -v $version >> ${runid}_${chunk}_tabgrp2.log 2>&1
pycmor.py $TABGRP_OPTS2 -r $runid -t "$tabgrp3" -d $vtabdir -k $chunk -o $outpath -v $version >> ${runid}_${chunk}_tabgrp3.log 2>&1
