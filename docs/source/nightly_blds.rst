
Nightly Builds
--------------

During the publication process for CMIP6, the development and use of :code:`pycmor`
will continue to change as needs arise to deal with failed conversions and problems
in the produced data. While these changes will hopefully result in expected changes, 
it is possible that unexpected changes may occur. As a result of this, in order to 
be notified when unexpected changes occur, a nightly build, continuous integration, 
or CI, pipeline has been built for the :code:`pycmor` software. 

As part of these "nightly builds", which will occur every night, we run a year
of conversion on ``rc3.1-his01`` for every table, using the "bleeding edge" version
of :code:`pycmor` and automatically perform a detailed analysis on the results
by inspecting "variable hashes" in the resulting files. In addition to this, we
use `validate <https://gitlab.science.gc.ca/ncs001/validate>`_ to produce plots
of these data, comparing the CanESM5 historical data to CanESM2, when possible.

At a high level, what these nightly builds aim to do is to notify us when
unexpected changes occur in the variable values. It does this by calculating an
integer hash associated with all the variable arrays in each converted file,
and comparing them to stored values in
:code:`bin/pycmor/continuous_integration/nightly_builds/var_hashes.json`. If changes
are noted, it simply provides a list of what variables were altered, but if
said variables have already been published (or "frozen"), then the nightly
build will be said to have failed. It should be noted that **if** variable
hashes are altered **for non-frozen** variables, then the nightly builds
automatically update and store these new hashes. However, if **frozen** variables
are altered, this automatic update of the stored hashes will not occur, and it
must be handled manually after addressing the cause of the hash update.

To accomplish this, the nightly-build "pipeline" runs are part of the gitlab's
continuous integration workflow, using the hash checking technology
discussed above. More on these technologies, along with where to find the
stored working directory, variable tables, and resulting validate plots can be
found below.

* `The Pipeline`_
* `Hash Checking`_
* `Nightly Build Results`_

.. note::

    In this document we will mention the location of the main nightly build
    configuration files and scripts, as well as where the nightly builds store
    working directories and output data. These two locations are likely to be
    altered in the future, and thus we refer to them as :code:`$NB_SCRPT_DIR`
    and :code:`$NB_STRG_DIR`, respectively. As of 2019-04-11, these are set to

    .. code-block:: bash

        NB_SCRPT_DIR=bin/pycmor/continuous_integration/nightly_builds/ 
        NB_STRG_DIR=/space/hall2/sitestore/eccc/crd/ccrn/users/scrd105/pycmor_nightly_build

    where :code:`$NB_SCRPT_DIR` is a relative path within the :code:`ncconv` repo, and 
    :code:`$NB_STRG_DIR` is an abosolute path on :code:`ppp2`.


The Pipeline
^^^^^^^^^^^^
The nightly build pipelines can be found `here
<https://gitlab.science.gc.ca/CanESM/ncconv/pipelines>`_, and the pertinent
pipelines can be identifyed by locating those that were executed on the
:code:`nightly-builds` branch (in the "Commit" column), with a "triggered" tag.
If a user clicks on the status icon, on the leftmost column, they are brought
to a more detailed view of the stages associated with said pipeline; each stage
can be thought of as a column on this display, and within each column there is
one or more jobs associated with said stage.

With that said the nightly-build pipeline has been broken into 5 stages:

1. **Run Pycmor**

   * This stage is the main conversion step where :code:`pycmor` is actually ran

2. **Document Conversion**

   This stage has two jobs

   a. *conv-summary*: prints a nice numeric summary of the entire conversion,
      i.e. how many variables successfully converted, or how many failed due to
      errors in options decks, etc.
   b. *produce-plots*: using `validate <https://gitlab.science.gc.ca/ncs001/validate>`_, 
      produces simple plots for all converted variables and stores them on 
      `hpfx <http://hpfx.science.gc.ca/~scrd104/pycmor_nightly_builds/>`_

3. **Summarize Table Conversions**

   * This stage has a "job" for each table which creates a more comprehensive
     summary of what occurred for said table. Specifically, these jobs show a
     list of variables that failed, and why.

4. **Check Deltas**

   * Like the 'Summarize Tables' stage, this one has a job for each CMOR table
     which simply checks the logs for hash changes. If any changes are noted,
     the altered variables are printed. **If a frozen** variable has changed,
     then after outputting what variables have been altered, they exit with a
     non-zero exit status, causing the job to fail, causing a nice red "X" to
     appear on the job. This will also halt the pipeline from proceeding to the
     next stage.

5. **Updated Nonfrozen hashes**

   * Provided this stage is executed, it check for any differences between the
     newly produced hash file and its stored counter part (described in the
     `Hash Checking`_ section), and updates the stored version
     if any non-frozen updates are noted. Note that this step will not be
     executed if any frozen updates are noted as the previous stage will have
     failed. **Updating the stored frozen hashes requires manual
     intervention**.

Hash Checking
^^^^^^^^^^^^^
It is not realistic to run the hash checking functionality for every year of
every experiment, for every variable, and thus it is turned off by default for
:code:`pycmor`. If a user wishes to turn on this functionality, they can do so
by running :code:`pycmor.py` with the :code:`--check_deltas` flag, which makes
:code:`pycmor` calculate (if applicable)/store hash information for every
variable seen in the tables of interest. The data is stored
the following dictionary format:

.. code-block:: javascript

    {
        "tas-Amon-rc3.1-his01-2005_2005": {
            "frozen": true,
            "hash": 2700954587488220678,
            "hash_prod_cmmt": "877d75fde79dd09108ac5c208600f2db9f01ce94"
            },

        ...
    }

where the :code:`${varname}-${CMORtable}-${runid}-${chunk}` represents a unique
"conversion key" for the data in question, :code:`hash` is the calculated
integer hash associated with the variable arrays (including dimensions),
:code:`hash_prod_cmmt` represents the :code:`ncconv` commit that produced said
variable hash, and :code:`frozen` is a boolean value that states whether the
:code:`hash` should be allowed to change or not. These integer hashes are
calculated are looping over all variables within a netcdf file, loading their
values and converting them into a string and then calculating a hash using
:code:`python`'s built in :code:`hash()` function. The resulting integer hashes
are then summed for all variables in the file.

If the hash checking functionality is used, when calculating the variable
hashes, :code:`pycmor` continually compares the results to stored version in
:code:`$NB_SCRPT_DIR/var_hashes.json`, and uses information in it to populate
the new dictionary. **If the calculated hash and the stored hash don't match**,
then :code:`hash_prod_cmmt` is set to the current :code:`HEAD` of
:code:`pycmor`, and the variable name is stored and logged into
:code:`pycmor_logs/CMORTABLE/hash_deltas.log`. Additionally, if the
:code:`frozen` equal :code:`true` in the stored file for said variable, then
the variable name is also logged in
:code:`pycmor_logs/CMORTABLE/frozen_hash_deltas.log`. **If no change is
noted**, then :code:`pycmor` adopts the :code:`hash_prod_cmmt` from the stored
version, and no additional logging it done. Note that the value of
:code:`frozen` is always inherited from the stored file, unless the conversion
key doesn't exist, in which case case, a fresh entry is created with
:code:`frozen` set to :code:`false`. At the end of the conversion process,
:code:`pycmor` creates a local :code:`var_hashes.json` file in the working
directory. 

Nightly Build Results
^^^^^^^^^^^^^^^^^^^^^

By design, these pipelines produce a lot of information that can be used get an
information on what happened during the conversion process. In addition to being
able to view the :code:`stderr` and :code:`stdout` for the executed scripts by
selecting the job of interest, they also store/produce the following:

1. **all produced logs and hash file**

   * Sometimes a user will need to manually inspect these files for more
     insight into what occured. As such, these files are automatically stored as
     "artefacts" from each pipeline, and as such can be downloaded via a button
     the very right of the pipeline page (there is an arrow, pointing down..
     for download). It should be noted that these artefacts are only accessible
     for a week after the pipeline has ran.  If you'd like to find these files
     **after** this deadline has been passed, you will need to navigate to the
     stored working directory for said pipeline (see below).

2. **the variable tables used in the conversion**

   * Prior to executing the conversion, in the :code:`run_pycmor` stage, the 
     convert job updates the variable json tables to match the current version 
     of the variable table spreadsheet. After doing this, it then stores the
     entire :code:`variable_tables` directory in :code:`${NB_STRG_DIR}/DATE-OF-BLD/`.

3. **the working directory contents for the conversion**

   * After the conversion, the convert job stores this in :code:`${NB_STRG_DIR}/DATE-OF-BLD/` 

4. **the produced netcdf files**

   * during the conversion process, :code:`pycmor` writes the output files to 
     :code:`${NB_STRG_DIR}/CMIP6`.

     .. note::
        
        Prior to each conversion, the netcdf files from previous nightly builds
        are removed. This is done so only files produced by the most recent 
        version of :code:`pycmor` are found here.

5. **validate figures from the resulting data**

   * a viewer has been setup on :code:`hpfx` to view the most recent nightly build plots. 
     Find it `here <http://hpfx.science.gc.ca/~scrd104/pycmor_nightly_builds/>`_
