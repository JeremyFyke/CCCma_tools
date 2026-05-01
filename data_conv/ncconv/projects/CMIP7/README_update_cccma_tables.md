## Updating CCCma tables in ncconv

This covers how to update CMIP7 CCCma tables in `ncconv` for a new CMIP7 Data Request (DR) version.

Updates might be needed to ensure QC compliance and/or when DR errors are corrected.
Naturally one would want to know what has changed in the new version - [see below](#sanity-check-on-new-dr-version) for how to do that.


### Workflow for updating CCCma tables

In an env where the [CMIP7 DR API](https://github.com/CMIP-Data-Request/CMIP7_DReq_software) has been installed (`pip install CMIP7-data-request-api`), do this to produce two json files containing the variables metadata from current and updated DR versions:
```bash
CMIP7_data_request_api_config variable_name uid
get_variables_metadata v1.2.2.2 current.json
get_variables_metadata v1.2.2.3 updated.json
```
In this example, DR version `v1.2.2.2` corresponds to the current set of CCCma tables, and DR version `v1.2.2.3` is the version to which the tables are being updated.

⚠️ Before going further, [a sanity check](#sanity-check-on-new-dr-version) on updating the DR version is important.

The `update_cccma_tables.py` tool is then used to create a new directory of CCCma tables. 
In the `ncconv` project directory (no special env needed):
```bash
cd projects/CMIP7  # this is the project dir
./update_cccma_tables.py CanDIAG CanESM5 current.json updated.json
```
In this example, the tables are for the `CanDIAG` diagnostic pipeline and the model `CanESM5`. 
Usage notes: `./update_cccma_tables.py -h`

The above command creates a new directory in the project folder:
```bash
cccma-tables-CanDIAG/CanESM5_v1.2.2.3
├── CMIP7-CCCma_aerosol_1hr_glb.json
├── CMIP7-CCCma_aerosol_3hr_glb.json
├── CMIP7-CCCma_aerosol_6hr_glb.json
...
```
with CCCma table json files.
CCCma-specific information from the previous version of the tables has been imported into the new ones, based on matching DR variables between old and new versions using their "uid" persistent unique identifier in the CMIP7 DR.
The old tables folder (`cccma-tables-CanDIAG/CanESM5` in this example) is *not* overwritten.
If confident that the new tables can replace the old, overwrite the old dir by changing the name of the new dir:
```bash
cd cccma-tables-CanDIAG
mv CanESM5_v1.2.2.3 CanESM5
```
and then commit the changes after a quick look at the `git diff` as a sanity check (i.e., do updates in the CCCma tables look as expected based on the incoming DR changes).

Recommended:

- Invoke with `-cs` to ensure a clean slate (removes any previous instance of the *new* tables dir).

- Invoke with `--cmor-tables-dir cmor-tables` to check the DR metadata against the project's CMOR tables. Since the CMOR tables are derived from the DR, they *should* be consistent if the CMOR tables version corresponds to the same DR version.

- To verify the DR version of the current CCCma tables, and to check the importing of CCCma-specific info is working correctly, invoke:
```bash
./update_cccma_tables.py CanDIAG CanESM5 current.json current.json
```
i.e., using the *current* DR version in place of the update. Then compare logfiles of the current and "new" tables:
```
./log_cmor_tables.py cccma-tables-CanDIAG/CanESM5 old.json  # create logfile for current tables
./log_cmor_tables.py cccma-tables-CanDIAG/CanESM5_v1.2.2.2 new.json  # create logfile for newly-generated tables dir
diff old.json new.json
```
If the old tables were successfully recreated, the diff will be blank.


### Sanity check on new DR version

The [workflow](#workflow-for-updating-cccma-tables) imports CCCma-specific information (`"CCCma TS var name"`, etc) from current CCCma tables into new ones.
It's assumed in doing this that the DR implementation carries over from the old to new DR version. 
That won't be true for variables where attributes that define the physical quantities and how they're sampled have changed (dimensions, units, ...).

One way to compare DR version changes is using the [web viewer tool](https://cmip-data-request.github.io/cmip7-dreq-webview/index.html).

Another is to use the DR API's command-line tool.
In the env with the DR API installed do:
```bash
compare_variables v1.2.2.2.json v1.2.2.3.json
```
using the same two json files from the [workflow above](#workflow-for-updating-cccma-tables). 
This produces output like
```bash
Wrote attributes.yaml
Loaded v1.2.2.2.json
Loaded v1.2.2.3.json
Total number of variables with differences: 213
Number of variables with differences in each metadata attribute:
  cell_measures   38
  cell_methods    10
  comment         36
  dimensions      52
  long_name       125
  modeling_realm  6
  standard_name   3
  units           2
Wrote missing_variables.json
Wrote diffs_by_variable.json
Wrote diffs_by_attribute.json
```
Inspect the produced json files for details on which variables were changed.
The content of `diffs_by_variable.json` and `diffs_by_attribute.json` is the same, the only difference is how it's organized (by variable or by metadata attribute).
The `attributes.yaml` files is produced if it doesn't already exist.
It specifies which attributes to check.
For example to check only `cell_methods` and `units`, edit the `compare_attributes` section to read:
```yaml
compare_attributes:
- units
- cell_methods
```

By default `compare_variables` checks for differences across *all* DR variables, but it's useful to know which *implemented* variables are affected.
To get a list of implemented variables, in the call to `update_cccma_tables.py` use the `-i` option to provide a filename for a list of implemented variables, e.g. `-i implemented.txt`.
This produces a simple text file listing variable names:
```bash
aerosol.abs550aer.tavg-u-hxy-u.mon.glb
aerosol.ccldncl.tavg-u-hxy-ccl.day.glb
aerosol.cdnc.tavg-al-hxy-u.mon.glb
...
```
Then call `compare_variables` using this list as a filter:
```bash
compare_variables v1.2.2.2.json v1.2.2.3.json -i implemented.txt
```
The comparison will now be restricted to only the variables listed in `implemented.txt`.


