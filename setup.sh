#!/bin/bash

git clone git@gitlab.science.gc.ca:ncs001/canesm_maestro_suite.git canesm_suite
mkdir hub logs sequencing stats listings
export SEQ_EXP_HOME=`pwd`
touch "logs/`date '+%Y%m%d'`000000_nodelog"
makelinks -f
