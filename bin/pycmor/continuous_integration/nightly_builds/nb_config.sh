# Nightly build config file

#============================
# Storage directory locations
#============================
export NB_STRG_DIR=/space/hall2/sitestore/eccc/crd/ccrn/users/rcs001/pycmor_nightly_build   # Storage directory for ALL builds
#export NB_STRG_DIR=${RUNPATH}/pycmor_nightly_build                          # Storage directory for ALL builds
export BLD_DIR=${NB_STRG_DIR}/`date +%Y-%m-%d`                              # Build specific storage directory
export NB_SCRPT_DIR=bin/pycmor/continuous_integration/nightly_builds        # Location of nighlty build scripts, with in the ncconv repo
export CMIP6_FINAL_DIR=/space/hall2/sitestore/eccc/crd/CMIP6/final/CMIP6    # Location of finalized/published vars

#=============
# git settings
#=============
export NB_BRANCH=nightly-build-updates                          # Branch used to track published updates
export NCCONV_REPO=git@gitlab.science.gc.ca:CanESM/ncconv.git   # Remote origin to push to

#==================
# validate settings
#==================
export VALIDATE_REPO=git@gitlab.science.gc.ca:ncs001/validate.git
export VALIDATE_BRANCH=pycmor-nightly-builds
export VALIDATE_DIR=${NB_STRG_DIR}/validate
export VALIDATE_VARLST=/home/rja001/netcdf_conversion/validation_lists/validation_variables_piControl_historical_priority123_dreq01.00.29_22Feb2019.pkl
export VALIDATE_WRKDIR=${NB_STRG_DIR}/validate-wrk
export VALIDATE_PLTDIR=/home/scrd104/public_html/pycmor_nightly_builds
export VALIDATE_DATADIR=${NB_STRG_DIR}/CMIP6/CMIP/CCCma/CanESM5/historical
