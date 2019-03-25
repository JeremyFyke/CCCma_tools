# Nightly build config file

# Directory locations
export NB_STRG_DIR=${RUNPATH}/pycmor_nightly_build                          # Storage directory for ALL builds
export BLD_DIR=${NB_STRG_DIR}/`date +%Y-%m-%d`                              # Build specific storage directory
export NB_SCRPT_DIR=bin/pycmor/continuous_integration/nightly_builds        # Location of nighlty build scripts, with in the ncconv repo
export CMIP6_FINAL_DIR=/space/hall2/sitestore/eccc/crd/CMIP6/final/CMIP6    # Location of finalized/published vars

# git settings
export NB_BRANCH=nightly-builds                                 # Branch used to track published updates
export NCCONV_REPO=git@gitlab.science.gc.ca:CanESM/ncconv.git   # Remote origin to push to
