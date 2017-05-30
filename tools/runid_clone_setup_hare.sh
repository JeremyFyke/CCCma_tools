#! /bin/sh
# set -x
# This "runid_clone_setup_hare.sh" script is to be put,
# revised as needed, and invoked from the same 
# subdirectory where "runid" base runid resides.

Run_Base_dir=`pwd`

# =========== Adjust this section as necessary:
# RUNID
runid='gcm18_02xxx' ; export runid
# target host
hst='hare' ; export hst
RUNPATH_ROOT=${RUNPATH_ROOT:-"/space/hall1/work/eccc/crd/ccrn"} ; export RUNPATH_ROOT
RUNPATH="$RUNPATH_ROOT/users/`whoami`" ; export RUNPATH

# Specify repos and versions to checkout. Could be command line options.
# CCCma_tools "git" version 
CCCma_TOOLS_REPO=git@gitlab.science.gc.ca:CanESM/CCCma_tools.git
CCCma_TOOLS_VER=${CCCma_TOOLS_VER:-'CanESM5_XC40_conversion'} ; export CCCma_TOOLS_VER
# CanAM "git" version
CanAM_REPO=git@gitlab.science.gc.ca:CanESM/CanAM.git
CanAM_VER=${CanAM_VER:-'CanESM5_XC40_conversion'} ; export CanAM_VER
# CanDIAG "git" version
CanDIAG_REPO=git@gitlab.science.gc.ca:CanESM/CanDIAG.git
CanDIAG_VER=${CanDIAG_VER:-'CanESM5_XC40_conversion'} ; export CanDIAG_VER

# ============ What follows should be OK as is:

# Ensure "$RUNPATH_ROOT" valid setting.
if [ -n "$RUNPATH_ROOT" -a -d "$RUNPATH_ROOT/." ; then
 :
else
 echo "Problem: Invalid $RUNPATH_ROOT subdirectory !"
 exit 1
fi
# Ensure "$RUNPATH" valid setting.
if [ -n "$RUNPATH" -a -d "$RUNPATH/." ] ; then
 :
else
 echo "Problem: Invalid RUNPATH=$RUNPATH !"
 exit 1
fi


# File to use under "$RUNPATH/PRODUCTION/${runid}/generic"
# in setting up "env_setup_file" file under the same subdirectory
# where the latter will be executed to setup the run environment.

generic_env_setup_file="${hst}_linux_setup_profile" ; export generic_env_setup_file

RUNID_ROOT="$RUNPATH/PRODUCTION/${runid}" ; export RUNID_ROOT
CCRNSRC="$RUNID_ROOT" ; export CCRNSRC

if [ -d "$RUNID_ROOT/." ] ; then
 echo "Sorry; $RUNID_ROOT already exists!"
 exit 1
fi

# Create $RUNID_ROOT and other subdirectories underneath it, and chekout 
# code for CCCma_tools,CanAM,CanDiag, ...
# from "git" repository into it.

echo "=== Proceed in creating subdirectories and get needed code "
echo "    from git repositories: Start at `date`" 
#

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

 # CCRNOPT="$RUNID_ROOT" ; export CCRNOPT
 CCRNOPT="/home/scrd102" ; export CCRNOPT
 CCRNOPTBIN="$CCRNOPT/package/bin" ; export CCRNOPTBIN
 RUNID_BIN="$RUNID_ROOT/bin" ; export RUNID_BIN
 [ ! -d "$RUNID_BIN/." ] && mkdir -m 1755 $RUNID_BIN 
 RUNID_LIB="$RUNID_ROOT/lib" ; export RUNID_LIB
 [ ! -d "$RUNID_LIB/." ] && mkdir -m 1755 $RUNID_LIB 
 SITE_ID='DrvlSC' ; export SITE_ID
 
else
 echo "Problem: Invalid $RUNID_ROOT subdirectory !"
 exit 1
fi
 
cd $RUNID_ROOT
ln -s scripts scripts_linux
ln -s source source_linux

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

#
[ ! -d "./bin_xc_linux64/." ] && mkdir -m 1755 bin_xc_linux64 || :
hash -r
DFLTPATH='/opt/pbs/13.0.401.160392/bin:/opt/cray/rca/1.0.0-2.0502.60530.1.62.ari/bin:/opt/cray/alps/5.2.4-2.0502.9774.31.11.ari/sbin:/opt/cray/dvs/2.5_0.9.0-1.0502.2188.1.116.ari/bin:/opt/cray/xpmem/0.1-2.0502.64982.5.3.ari/bin:/opt/cray/pmi/5.0.10-1.0000.11050.0.0.ari/bin:/opt/cray/ugni/6.0-1.0502.10863.8.29.ari/bin:/opt/cray/udreg/2.3.2-1.0502.10518.2.17.ari/bin:/opt/cray/craype/2.5.4/bin:/opt/cray/cce/8.4.6/cray-binutils/x86_64-unknown-linux-gnu/bin:/opt/cray/cce/8.4.6/craylibs/x86-64/bin:/opt/cray/cce/8.4.6/cftn/bin:/opt/cray/cce/8.4.6/CC/bin:/opt/cray/switch/1.0-1.0502.60522.1.61.ari/bin:/opt/cray/eslogin/eswrap/1.3.3-1.020200.1278.0/bin:/opt/modules/3.2.10.3/bin:/home/scrd103/bin:/usr/local/bin:/usr/bin:/bin:/usr/bin/X11:/usr/X11R6/bin:/usr/games:/usr/lib/mit/bin:/usr/lib/mit/sbin:/sbin:/usr/sbin:/usr/lib/qt3/bin:/opt/dell/srvadmin/bin:/opt/cray/bin' ; export DFLTPATH
# PATH=`$SCRIPTS/subproc/clnstrng "$RUNID_ROOT/bin_xc_linux64:$RUNID_BIN:$SCRIPTS/comm:$SCRIPTS/subproc:$SCRIPTS/sx:$RTEXTBLS:$RTEXTBLS/svpgm:$CCRNOPTBIN:$RTEXTBLS/lopgmhr:$DFLTPATH" ':'` ; export PATH
PATH="$RUNID_ROOT/bin_xc_linux64:$RUNID_BIN:$SCRIPTS/comm:$SCRIPTS/subproc:$SCRIPTS/sx:$RTEXTBLS:$RTEXTBLS/svpgm:$CCRNOPTBIN:$RTEXTBLS/lopgmhr:$DFLTPATH" ; export PATH
hash -r

cd $RUNID_ROOT
if [ ! -d "$RUNID_ROOT/source/." -a ! -d "$RUNID_ROOT/scripts/." ] ; then
 [ -d "$RUNID_ROOT/TMPSRC/." ] && mv $RUNID_ROOT/TMPSRC/* $RUNID_ROOT  && rmdir TMPSRC || exit 1
 PATH=`$SCRIPTS/subproc/clnstrng "$PATH" ':'` ; export PATH
 hash -r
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


if [ -s "$RUNPATH/PRODUCTION/${runid}/tools/compile_CanDIAG_${hst}" ] ; then
 cd $RUNPATH/PRODUCTION/${runid}/tools
 # Attempt creating needed program executables under "executables" subdirectory.
 time ./compile_CanDIAG_${hst}
 [ -s "$RUNPATH/PRODUCTION/${runid}/generic/env_setup_file" ] && echo "Setup file to target: $RUNPATH/PRODUCTION/${runid}/generic/env_setup_file" || :
else
 echo "Missing expected $RUNPATH/PRODUCTION/${runid}/tools/compile_CanDIAG_${hst} file!"
fi
