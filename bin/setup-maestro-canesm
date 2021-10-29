#!/bin/bash
maestro_repo="git@gitlab.science.gc.ca:rcs001/canesm_maestro_suite.git"
canesm_repo="git@gitlab.science.gc.ca:rcs001/CanESM5.git"
canesm_ver="cccjob-free-run"
maestro_ver="dev-maestro-suite"
runid="maestro-test"
canesm_src_dir="/home/ords/crd/ccrn/$(whoami)/${runid}/CanESM"
config="ESM"

#----------------------------------------------------------------
# setup maestro dir for the runid experiment and navigate into it
#----------------------------------------------------------------
git clone $maestro_repo $runid
cd $runid
git checkout $maestro_ver
mkdir hub logs sequencing stats listings
export WRK_DIR=$(pwd)
export SEQ_EXP_HOME=$WRK_DIR
touch "logs/$(date '+%Y%m%d')000000_nodelog"
makelinks -f

#-----------------------
# get CanESM source code
#-----------------------
git clone --recursive $canesm_repo $canesm_src_dir
( cd $canesm_src_dir ; git scheckout $canesm_ver )
ln $canesm_src_dir CanESM_source_link

#-----------------------
# get files for this run
#-----------------------
# get high level config file
cp ${canesm_src_dir}/CONFIG/${config}/canesm.cfg .
sed -i "s/^runid=.*/runid=${runid}/g" ${WRK_DIR}/canesm.cfg
sed -i "s:nemo_repo=.*:nemo_repo=${canesm_src_dir}/CanNEMO/:g" ${WRK_DIR}/canesm.cfg
sed -i "s:cancpl_repo=.*:cancpl_repo=${canesm_src_dir}/CanCPL/:g" ${WRK_DIR}/canesm.cfg

# environment file
echo "runid_env=${runid} ; export runid_env" > $WRK_DIR/env_setup_file
echo "CUSTOM_ENV_FILE=$WRK_DIR/env_setup_file ; export CUSTOM_ENV_FILE" >> $WRK_DIR/env_setup_file
echo "CCRNSRC=$(dirname $canesm_src_dir) ; export CCRNSRC" >> $WRK_DIR/env_setup_file
echo "WRK_DIR=$WRK_DIR ; export WRK_DIR" >> $WRK_DIR/env_setup_file
echo "SEQ_EXP_HOME=$WRK_DIR ; export SEQ_EXP_HOME" >> $WRK_DIR/env_setup_file
cat ${canesm_src_dir}/CCCma_tools/generic/raw_env_setup_file >> ${WRK_DIR}/env_setup_file

# binary files
cd bin
ln -s ${canesm_src_dir}/CONFIG/COMMON/compile-canesm.sh .
ln -s ${canesm_src_dir}/CONFIG/COMMON/save_restart_files .
ln -s ${canesm_src_dir}/CONFIG/COMMON/tapeload_rs .
ln -s ${canesm_src_dir}/CCCma_tools/scripts/comm/config-canesm .
cd - >> /dev/null 2>&1



