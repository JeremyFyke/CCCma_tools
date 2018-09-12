# CanPublish
## Cloning this repository
CanPublish contains a number of submodules pointing to various dependencies both
within the CCCma and on public repositories on Github. Cloning CanPublish 
recursively allows for all submodules to be initialized and pulled down as well
```
git clone --recursive git@gitlab.science.gc.ca:ras003/CanPublish.git
```
## Purpose
This repository houses or points to all scripts, programs, and dependencies 
needed to convert raw model output from CanESM5 to the final, published form
including conversion to timeseries, unit conversion, and CMOR-ization.