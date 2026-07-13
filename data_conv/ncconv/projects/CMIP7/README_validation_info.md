## Updating CCCma tables in ncconv

The script `update_validation_cccma_tables.py` will update the validation status and (optionally) version of variables in CCCma tables.
This sets these fields in the json files:
```json
    "CCCma validation status": "approved",
    "CCCma version": "v20190429"
```
Although the `version` is an official CMIP parameter (found in the CMORized output directory path), its entry in the tables is prefixed with "CCCma" here to indicate it's specified by us
(as opposed to `frequency`, `region`, etc, which are set by the data request).

Usage example where both validation status and version are set:
```bash
./update_validation_cccma_tables.py cccma-tables-CanDIAG/CanESM6-0-MR validation_info/variable_status_CMIP7_CanESM6.0.csv --set-version v20260629
```
using the `--set-version` option to initialize the version string of all variables to the value passed.
By default tables are written to a tmp dir `.validation/cccma-tables-CanDIAG/CanESM6-0-MR`.
Copy them into the CCCma tables dir, sanity check the git diff, and commit the changes.

Usage example setting only validation status, and overwriting existing files:
```bash
./update_validation_cccma_tables.py cccma-tables-CanDIAG/CanESM6-0-MR validation_info/variable_status_CMIP7_CanESM6.0.csv -c --outdir .
```
Option `--outdir .` writes to the `cccma-tables-CanDIAG/CanESM6-0-MR` sub-directory of the current directory, which combined with `-c` (clobber) overwrites existing files in one step (use with caution).


### How to get the validation file

```bash
ssh hpcr7-vis6  # node the validation db cluster runs on
cd YOUR_PATH_TO_NCCONV/projects/CMIP7/validation_info/
source activate_validation_env.sh
./download_validation_files.sh 
```

Example output files are in `validation/examples`.
