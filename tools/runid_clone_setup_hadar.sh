#! /bin/sh
# set -x
# This "runid_clone_setup_hadar.sh" script is to be put,
# revised as needed, and invoked from the same 
# subdirectory where "runid" base runid resides.

Run_Base_dir=`pwd`

# =========== Adjust this section as necessary:
# RUNID
runid='gcm18_02xxx' ; export runid
# target host
hst='hadar' ; export hst
RUNPATH=${RUNPATH:-'/fs/dev/crb/had03/data'} ; export RUNPATH
RUNPATH_ROOT="$RUNPATH/`whoami`" ; export RUNPATH_ROOT

# Specify repos and versions to checkout. Could be command line options.
# CCCma_tools "git" version 
CCCma_TOOLS_REPO=git@gitlab.science.gc.ca:CanESM/CCCma_tools.git
CCCma_TOOLS_VER=${CCCma_TOOLS_VER:-'master'} ; export CCCma_TOOLS_VER
# CanAM "git" version
CanAM_REPO=git@gitlab.science.gc.ca:CanESM/CanAM.git
CanAM_VER=${CanAM_VER:-'master'} ; export CanAM_VER
# CanDIAG "git" version
CanDIAG_REPO=git@gitlab.science.gc.ca:CanESM/CanDIAG.git
CanDIAG_VER=${CanDIAG_VER:-'master'} ; export CanDIAG_VER

# ============ What follows should be OK as is:

RUNID_ROOT="$RUNPATH_ROOT/PRODUCTION/${runid}" ; export RUNID_ROOT
CCRNSRC="$RUNID_ROOT" ; export CCRNSRC

# File to use under "$RUNPATH_ROOT/PRODUCTION/${runid}/generic"
# in setting up "env_setup_file" file under the same subdirectory
# where the latter will be executed to setup the run environment.

generic_env_setup_file="${hst}_aix_setup_profile" ; export generic_env_setup_file

if [ -d "$RUNPATH_ROOT/PRODUCTION/${runid}/." ] ; then
 echo "Sorry; $RUNPATH_ROOT/PRODUCTION/${runid} already exists!"
 exit 1
fi

# Create $RUNPATH_ROOT/PRODUCTION/${runid} and other subdirectories
# underneath it, and chekout code for CCCma_tools,CanAM,CanDiag, ...
# from "git" repository into it.
#!!!!!!!!

echo "=== Proceed in creating subdirectories and get needed code "
echo "    from git repositories: Start at `date`" 
#

# Ensure "$RUNPATH" valid setting.
if [ -n "$RUNPATH" -a -d "$RUNPATH/." ] ; then
 # RUNPATH_ROOT="$RUNPATH/`whoami`" ; export RUNPATH_ROOT
 RUNPATH_ROOT=${RUNPATH_ROOT:-"$RUNPATH/`whoami`"} ; export RUNPATH_ROOT
else
 echo "Problem: Invalid RUNPATH=$RUNPATH !"
 exit 1
fi
[ ! -d "$RUNPATH_ROOT/." ] && mkdir -m 1755 $RUNPATH_ROOT || :
if [ ! -d "$RUNPATH_ROOT/." ] ; then
 echo "Problem: Invalid $RUNPATH_ROOT subdirectory !"
 exit 1
fi

[ ! -d "$RUNID_ROOT/." ]  && mkdir -p -m 1755 $RUNID_ROOT || :
if [ -d "$RUNID_ROOT/." ] ; then
 cd $RUNID_ROOT
 HMTMP="$RUNID_ROOT/tmp" ; export HMTMP
 [ ! -d "$HMTMP/." ] && mkdir -m 1755 $HMTMP 
 OUTPUTQ="$RUNID_ROOT/.queue" ; export OUTPUTQ
 [ ! -d "$OUTPUTQ/." ] && mkdir -m 1755 $OUTPUTQ
 [ ! -d "$OUTPUTQ/.data/." ] && mkdir -m 1755 $OUTPUTQ/.data 
 [ ! -d "$OUTPUTQ/.crawork/." ] && mkdir -m 1755 $OUTPUTQ/.crawork 
 RTEXTBLS="$RUNID_ROOT/executables" ; export RTEXTBLS
 [ ! -d "$RTEXTBLS/." ] && mkdir -m 1755 $RTEXTBLS 
 SCRIPTS="$RUNID_ROOT/scripts" ; export SCRIPTS
 # [ ! -d "$SCRIPTS/." ] && mkdir -m 1755 $SCRIPTS 

 ### Skip creating "$CCRNSRC/source" since it's handled further below
 # [ ! -d "$CCRNSRC/source/." ] && mkdir -m 1755 $CCRNSRC/source 

 CCRNOPT="$RUNID_ROOT" ; export CCRNOPT
 CCRNOPTBIN="$CCRNOPT/package/bin" ; export CCRNOPTBIN
 RUNID_BIN="$RUNID_ROOT/bin" ; export RUNID_BIN
 [ ! -d "$RUNID_BIN/." ] && mkdir -m 1755 $RUNID_BIN 
 RUNID_LIB="$RUNID_ROOT/lib" ; export RUNID_LIB
 [ ! -d "$RUNID_LIB/." ] && mkdir -m 1755 $RUNID_LIB 
 SITE_ID='Dorval' ; export SITE_ID
 
else
 echo "Problem: Invalid $RUNID_ROOT subdirectory !"
 exit 1
fi
 
cd $RUNID_ROOT
# ln -s $SCRIPTS scripts_aix
ln -s scripts scripts_aix
ln -s source source_aix

# Checkout targeted git repositories 

# Abort if TMPSRC sub-directory already exists, else create it
if [ -d "TMPSRC" ]; then
   echo "TMPSRC exists, exiting"
   exit 1
else
  mkdir TMPSRC
  cd TMPSRC
  BASE_DIR=$PWD
  mkdir source
  SOURCE_DIR="$BASE_DIR/source"
  mkdir tmp_chkout # temp place to checkout repos
  cd tmp_chkout
  TMP_CHK=$PWD
fi
# clone the tools with recursive to get submodules
git clone --recursive $CCCma_TOOLS_REPO CCCma_tools
cd CCCma_tools
git checkout $CCCma_TOOLS_VER
### NEED TO CALL make to compile any ccc2nc and cccjob binaries here ###
rm -rf .git # dont want git crud
rm -rf ccc2nc_dir/.git*
rm -rf cccjob_dir/.git*
(pwd ; \ls -ld * )
mv * $BASE_DIR
cd $BASE_DIR/cccjob_dir

# This should be in the Makefile, here for now since makefile is bust
function sync_local {
          rsync -Ca  --delete-excluded \
          --chmod=Dg+rx,Fg+r,g+X               \
          --include '/bin/'                    \
          --include '/bin/cccjob'              \
          --include '/bin/cccjob_driver'       \
          --include '/bin/make_file_name_list' \
          --include '/bin/data_file_lists'     \
          --include '/bin/splice_job_string'   \
          --include '/bin/check_jobs'          \
          --include '/bin/ncgm2pdf'  \
          --include '/bin/lsarc'     \
          --include '/bin/lsdat'     \
          --include '/bin/days_since'\
          --include '/bin/qdump'     \
          --include '/bin/qload'     \
          --include '/bin/qtrans'    \
          --include '/bin/qrun'      \
          --include '/bin/mvcccd'    \
          --include '/bin/jobdiff'    \
          --include '/lib/'          \
          --include '/lib/missing/'  \
          --include '/lib/jobdefs/'  \
          --include '/lib/jobdefs/*_jobdef'  \
          --include '/lib/updates/'  \
          --include '/lib/libdb_3.3.11_aix51-ppc-64/'  \
          --include '/lib/libdb_3.3.11_aix51-ppc-64/libdb*'  \
          --include '*.pm'           \
          --include 'rcm_PARAMETERS' \
          --include '*_update'       \
          --exclude '**' ./ ./pub/
}

sync_local
cd $TMP_CHK
(\rm -rf $TMP_CHK/* || : )

printf "\n\n *** \n  Successfully checked out CCCma_tools ${CCCma_TOOLS_VER} into TMPSRC. \n\n"

# clone the AGCM, checkout a specific version, copy contents up.
git clone $CanAM_REPO CanAM
cd CanAM
git checkout $CanAM_VER
rm -rf .git # dont want git crud
rm -f Readme.md
(pwd ; \ls -ld * )
  mv * $SOURCE_DIR
cd $TMP_CHK
(\rm -rf $TMP_CHK/* || : )

# clone the DIAG, checkout a specific version, copy contents up.
git clone $CanDIAG_REPO CanDIAG
cd CanDIAG
git checkout $CanDIAG_VER
rm -rf .git # dont want git crud
rm -f Readme.md
(pwd ; \ls -ld * )
  cp -rp * $SOURCE_DIR
## Activate "-P" if warranted
# cp -rpP * $SOURCE_DIR
cd $BASE_DIR

rm -rf $TMP_CHK
(pwd ; \ls -ld * )

printf "\n\n *** \n  Successfully checked out CanAM ${CanAM_VER} and CanDIAG ${CanDIAG_VER} into TMPSRC. \n\n"

#XXXXXXXXXXXXXXX
#
[ ! -d "./bin_aix/." ] && mkdir -m 1755 bin_aix || :
hash -r
DFLTPATH="/usr/bin:/etc:/usr/sbin:/usr/ucb:/usr/bin/X11:/sbin:/usr/java14/jre/bin:/usr/java14/bin:/usr/lpp/LoadL/full/bin:/opt/ssm/all/bin:/opt/ssm/aix53-ppc-64/bin:/opt/ssm/aix53-ppc-32/bin:/opt/ssm/aix51-ppc-32/bin:/opt/csm/bin:/usr/vac/bin:/usr/vacpp/bin:/usr/lpp/LoadL/scheduler/full/bin:/opt/freeware/bin:/opt/ssm/totalview_8.15.7.6_aix53-ppc-64/bin:/usr/lpp/mmfs/bin" ; export DFLTPATH
# PATH=`$SCRIPTS/subproc/clnstrng "$RUNID_ROOT/bin_aix:$RUNID_BIN:$SCRIPTS/comm:$SCRIPTS/subproc:$SCRIPTS/sx:$RTEXTBLS:$RTEXTBLS/svpgm:$CCRNOPTBIN:$RTEXTBLS/lopgmhr:$DFLTPATH" ':'` ; export PATH
PATH="$RUNID_ROOT/bin_aix:$RUNID_BIN:$SCRIPTS/comm:$SCRIPTS/subproc:$SCRIPTS/sx:$RTEXTBLS:$RTEXTBLS/svpgm:$CCRNOPTBIN:$RTEXTBLS/lopgmhr:$DFLTPATH" ; export PATH
hash -r

cd $RUNID_ROOT
if [ ! -d "$RUNID_ROOT/source/." -a ! -d "$RUNID_ROOT/scripts/." ] ; then
 [ -d "$RUNID_ROOT/TMPSRC/." ] && mv $RUNID_ROOT/TMPSRC/* $RUNID_ROOT  && rmdir TMPSRC || exit 1
 PATH=`$SCRIPTS/subproc/clnstrng "$PATH" ':'` ; export PATH
 hash -r
 #### Temporary fix...
 [ -d "$RUNID_ROOT/cccjob_dir/." -a ! -d "$RUNID_ROOT/cccjob_dir/pub/." ] && ( cd  $RUNID_ROOT/cccjob_dir ; ln -s /home/crb_ccrn/pollux/acrn/016/source_env/cccjob_dir/pub pub  || : ) || :
else
 echo "Sorry; source and/or scripts subdirectory exists already!"
 exit 1
fi
if [ -s "$RUNID_ROOT/generic/env_setup_file" ] ; then
 echo "WARNING - File $RUNID_ROOT/generic/env_setup_file already exists and is expected to be valid"
 \ls -ld $RUNID_ROOT/generic/env_setup_file
 echo "You need to have it recreated if it should have different contents in it"
else
 if [ -n "$generic_env_setup_file" -a -s "$RUNID_ROOT/generic/$generic_env_setup_file" ] ; then
  echo "Attempt setting up generic/env_setup_file from $RUNID_ROOT/generic/$generic_env_setup_file "
  (\rm -f $RUNID_ROOT/generic/env_setup_file || : )
 echo " echo ' -- env_setup_file setup underway -- ' " > $RUNID_ROOT/generic/env_setup_file
 echo " RUNPATH=$RUNPATH ; export RUNPATH
 CanAM_VER=$CanAM_VER ; export CanAM_VER
 CanDIAG_VER=$CanDIAG_VER ; export CanDIAG_VER
 CCCma_TOOLS_VER=$CCCma_TOOLS_VER ; export CCCma_TOOLS_VER
 runid=$runid ; export runid " >> $RUNID_ROOT/generic/env_setup_file
 cat $RUNID_ROOT/generic/$generic_env_setup_file >> $RUNID_ROOT/generic/env_setup_file
 ls -ld $RUNID_ROOT/generic/$generic_env_setup_file $RUNID_ROOT/generic/env_setup_file
 else
  echo "Expected $RUNID_ROOT/generic/$generic_env_setup_file file is missing!"
  echo "Skipped setting up $RUNID_ROOT/generic/env_setup_file "
 fi
fi
if [ ! -s "$Run_Base_dir/rsubx" -a -s "$RUNID_ROOT/generic/env_setup_file" ] ; then
echo "#! /bin/sh
. $RUNID_ROOT/generic/env_setup_file
hash -r " > $Run_Base_dir/rsubx
echo 'exec rsub  "$*"' >> $Run_Base_dir/rsubx
chmod a+rx $Run_Base_dir/rsubx 
echo "Created $Run_Base_dir/rsubx interface script for job submission"
fi
set -x
pwd
\ls -al
set +x
echo "=== End of cloning at `date`" 
#!!!!!


if [ -s "$RUNPATH_ROOT/PRODUCTION/${runid}/tools/compile_CanDIAG_${hst}" ] ; then
 cd $RUNPATH_ROOT/PRODUCTION/${runid}/tools
 # Attempt creating needed program executables under "executables" subdirectory.
 time ./compile_CanDIAG_${hst}
 [ -s "$RUNPATH_ROOT/PRODUCTION/${runid}/generic/env_setup_file" ] && echo "Setup file to target: $RUNPATH_ROOT/PRODUCTION/${runid}/generic/env_setup_file" || :
else
 echo "Missing expected $RUNPATH_ROOT/PRODUCTION/${runid}/tools/compile_CanDIAG_${hst} file!"
fi
