[![build status](https://gitlab.science.gc.ca/CanESM/ncconv/badges/pycmor/build.svg)](https://gitlab.science.gc.ca/CanESM/ncconv/commits/pycmor)

# CCCma NetCDF cmorization

## Purpose
This repository houses or points to all scripts, programs, and dependencies 
needed to convert raw model output from CanESM5 to the final, published form
including conversion to timeseries, unit conversion, and CMOR-ization.

As of December 2018, we are moving forward with a `python` implementation for
our interface with the `CMOR` software. For information on how to use/work with
this software, users are encouraged to visit the
[docs](https://goc-dx.science.gc.ca/~scrd104/documentation/pycmor/)

Move to subtrees
----------------

Submodules were removed, and sub-trees were added using the built in subtree command. The subtrees are:

        path = cmor_tools/cmip6-cmor-tables
        url = git@gitlab.science.gc.ca:CanESM/cmip6-cmor-tables.git
        tracking: cccma (78190e5d3f)

        path = cmor_tools/CMIP6_CVs
        url = https://github.com/WCRP-CMIP/CMIP6_CVs.git
        tracking: 6.2.54.2
        
These should be updatable using git subtree pull. Changes made to these repositories can
be pushed to the upstream repositories with git subtree push.
