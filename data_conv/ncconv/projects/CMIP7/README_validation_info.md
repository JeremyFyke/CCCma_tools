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


### How to get the validation files

The script `download_validation_files.sh` generates these files.
To generate them, `ssh` to the node the validation database cluster runs on:
```bash
ssh hpcr7-vis6
```
Go the the dir where the validation files will be stored:
```bash
cd YOUR_PATH_TO_NCCONV/projects/CMIP7/validation_info/
```
The `psql` command from the `postgresql` package is used by `download_validation_files.sh`.
To get acces to it, use an existing installed version: 
```bash
source postgresql_export.sh
```
or by sourcing an env that has it:
```bash
conda activate env_validation_db
```
If an env needs to be created first, use the provided env file (name of the env is arbitrary):
```bash
conda env create --name env_validation_db -f env_validation_db.yml
```
Finally, create the validation files from the database cluster:
```bash
./download_validation_files.sh 
```

Example output files are in `validation/examples`.
