
## Using the WCRP compliance checker on CMORized netCDF files

A compliance-checking tool for WCRP projects (CMIP7, CORDEX-CMIP6, etc) is available to verify that netCDF files have been correctly standardized, i.e. have been CMORized correctly.
This means that they have the correct format and use the correct Controlled Vocabulary (CV) terms/values defined for each project.
What is considered "correct" for each project is defined by the checks specified for it in a config file that comes with the compliance checker software.

This doc explains basic setup and running of the checker.
See these docs for more details:

- WCRP compliance checker: <https://esgf.github.io/cc-plugin-wcrp/>
- CMIP7 guidance on the checker: <https://wcrp-cmip.github.io/cmip7-guidance/docs/CMIP7/Guidance_for_modellers/#7-software-for-checking-output>
- `esgvoc` docs: <https://esgf.github.io/esgf-vocab/> (esgvoc is the "source of truth" for CVs info, providing via a CLI and a python API)

### Install

On science (hpcr7-vis, etc) create an env:

```bash
/home/scrd102/python/python3.14 -m venv qc
source qc/bin/activate
pip install --upgrade pip
pip install cc-plugin-wcrp
esgvoc use universe@latest cmip7@latest
```

The env name (here "qc") is arbitrary. 
The above `esgvoc` command ensures the latest CVs (controlled vocabularies) are used for the project being checked.
Here CMIP7 is the example, but it could be a different project, for example CORDEX-CMI6P:
```bash
esgvoc use cordex-cmip6@latest
```
Note, the "universe" is used by all WCRP projects (it defines a set of common terms shared by all projects).
Use `esgvoc list` to see all installed projects and their versions, and `esgvoc --help` for more stuff that can be done with `esgvoc`.

### Run the checker

With CMORized output in some dir `output`:
```bash
compliance-checker -t wcrp_cmip7:1.0 output/MIP-DRS7/CMIP7/CMIP/CCCma/CanESM5-1/piControl/r1i1p2f1/glb/mon/pr/tavg-u-hxy-u/g120/v20260626/pr_tavg-u-hxy-u_mon_glb_g120_CanESM5-1_piControl_r1i1p2f1_600001-600012.nc
```
or this is equivalent:
```bash
cd output/MIP-DRS7/CMIP7/CMIP/CCCma/CanESM5-1/piControl/r1i1p2f1/glb/mon/pr/tavg-u-hxy-u/g120/v20260626/
compliance-checker -t wcrp_cmip7:1.0 $PWD/pr_tavg-u-hxy-u_mon_glb_g120_CanESM5-1_piControl_r1i1p2f1_600001-600012.nc
```
The checker needs to "see" the dir path since that's one of the things it checks.
The above produces a summary on the stdout indicating the checks that failed, and their severity (Mandatory vs. Warning).
A report can also be written to a file, e.g.
```bash
compliance-checker -t wcrp_cmip7:1.0 $PWD/pr_tavg-u-hxy-u_mon_glb_g120_CanESM5-1_piControl_r1i1p2f1_600001-600012.nc -f json -o report.json
```
Other output formats are available, see `compliance-checker -h` for options.
To see a list of all checks available:
```bash
 compliance-checker --list-tests
```
returns (as of 26 June 2026):
```
IOOS compliance checker available checker suites:
 - acdd:1.1
 - acdd:1.3
 - cf:1.10
 - cf:1.11
 - cf:1.6
 - cf:1.7
 - cf:1.8
 - cf:1.9
 - ioos:0.1
 - ioos:1.1
 - ioos:1.2
 - ioos_sos:0.1
 - wcrp_cmip6:1.0
 - wcrp_cmip6plus:1.0
 - wcrp_cmip7:1.0
 - wcrp_cordex_cmip6:1.0
 - wcrp_data:1.0
 ```
Note, the version number indicated in these (e.g. the "1.0" in "wcrp_cmip7:1.0") versions the configuration of the checker.
It's not a Data Request or CVs version identifier (those are versioned separately, and the checker uses `esgvoc` to get info about them).
