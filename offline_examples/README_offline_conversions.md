### Steps for running offline conversions with ncconv

Running offline converisons can be useful for developing / testing ncconv.
For example, when adding new variables to the CCCma tables.
Here is a workflow to help users do that.
The ncconv docs also indicate this, but as of Jan 2026 some of it is out of date.
These instructions have been tested on U3.


First get ncconv and activate an env that has CMOR:
```bash
git clone git@gitlab.science.gc.ca:CanESM/ncconv.git
cd ncconv
git checkout update_CMIP7_DR_v1.2.2.3 # TEMPORARY, will remove when this branch is merged
conda activate /fs/homeu3/eccc/crd/ords/cccma/rja001/.conda/envs/rja_cmor3.14.2
```

Please note that:
- possibly `load_cccma_env` needs to be invoked to make conda available, or use your own conda such as miniforge.
- If `conda activate` doesn't work, try `source activate`.
- The `rja_cmor3.14.2` is just an example, you can another env if it has the dependencies,
- however note that CMIP7 conversions require CMOR version 3.14.2 at minimum;
- CMIP6 conversions are less fussy, but *should* continue to work fine with the most recent CMOR.

Then, finish setting up:
```bash
pycmor/config-pycmor
cd netcdfconv/
load_cccma_env   # this provides access to the ACCESS utility, which ncconv requires
source path_export.sh 
```

In `ncconv/offline_examples` there are some example files to help running offline, which should be copied for into the ncconv local working dir:

- `callcp_cmip7_dev.sh`: calling script to run ncconv interactively in bash. Like the default `callcp.sh` but with examples for both CMIP6 and CMIP7 projects, and also both CanDIAG and CanPROC diagnostic pipelines. This is basically the configuration file for running offline conversions. Edit it to specify which variables to convert.

- `experiments.json`: this file can be used to specify the run-specific metadata that would by default be provided by the "experiments table". The default format is a large text file in TWiki table format. If you use `experiments.json`, it needs to contain an entry for the runid specified in the calling script, and also one for its parent run.

- `make_runpath_database.sh`: if you don't already have a runpath database with the input data files ncconv needs, this can be used to create one in the ncconv local working dir. If you have one already then ignore this, but note that its path has to be specified in the calling script.

Edit the above files as needed.
For CMIP7 conversions, there is temporarily an extra step until CanESM `source_id`'s are added to the official `CMIP7_CV.json` file.
In `projects/CMIP7/cccma_user_input_CMIP7.json` change this line:
```
           "_controlled_vocabulary_file": "CMIP7_CV.json",
```
to
```
           "_controlled_vocabulary_file": "../CMIP7_CV_testing.json",
```
⚠️ This change should *not* be committed to the repo!
The `CMIP7_CV_testing.json` file should be identical to the official `CMIP7_CV.json` file except for the addition of a `CanESM5` source_id (or add whatever `source_id` you need to use following this example).


Finally, run the conversion by invoking the calling script in the local ncconv working dir:
```bash
./callcp_cmip7_dev.sh
```

If it works, the stdout should indicate that at least one netcdf file was written. For example, for CMIP6:
```bash
Wrote CMORized output file: output/CMIP6/CMIP/CCCma/CanESM5/piControl/r1i1p2f1/Amon/pr/gn/CanDIAG_v01/pr_Amon_CanESM5_piControl_r1i1p2f1_gn_600001-600012.nc
```
or for CMIP7:
```bash
Wrote CMORized output file: output/MIP-DRS7/CMIP7/CMIP/CCCma/CanESM5/piControl/r1i1p2f1/glb/mon/pr/tavg-u-hxy-u/gn/CanDIAG_v01/pr_tavg-u-hxy-u_mon_glb_gn_CanESM5_piControl_r1i1p2f1_600001-600012.nc
```
If it doesn't work, the stdout *might* indicate what went wrong (you might need to scroll back a ways) but note ncconv also produces various logfiles that will appear in the working dir / subdirs. The ones in `cmor_logs/` are useful for tracking down CMOR errors.

-------------------

### Updates history

27 Apr 2026:
- Removed U2 instructions here since U2 is gone
- Minimum CMOR version for CMIP7 is updated for 3.14.2


