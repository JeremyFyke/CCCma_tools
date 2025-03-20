Config Breaking Changes
=======================

.. contents:: Table of Contents
   :local:

As ``imsi`` progresses, developers will make an effort to keep the configuration files *relatively*
stable, in order to limit the amount of times users of ``imsi`` need to update their config files in order to
use the latest updates from ``imsi``.

However, there will be times when ``imsi`` needs updates that *will* be considered "config breaking" and
users *will* need to update their config files in order to use the latest version(s). This page is meant to
document this versioning practice.

Versioning Practice
-------------------
As is common in semantic versioning, ``imsi`` utilizes the following versioning scheme:

**Major.Minor.Patch**

where:

* Major: will be incremented with new major releases
* Minor: **will be incremented when config breaking changes are introduced**
* Patch: will be incremented as updates are added to address bugs, or add small new features

Notably, with the release of ``imsi`` ``0.4.0``, it now expects a ``version_requirements.json`` file
**directly beneath** ``imsi_config``, which should look like:

.. code-block:: json

    {
        "version_requirements_description" : [ "Defines the imsi version requirements for these configurations." ],
        "imsi_version_requirements" : "Y.X"
    }

where ``Y.X`` should be replaced by the ``Major.Minor`` version that your configuration files were created for.
For example, if the config files were created for versions ``0.4.*``, ``imsi_version_requirements`` should be set to
``0.4``.

Missing Version Requirements Files?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

If your ``imsi-config`` directory doesn't contain any version requirements document, you'll see something like this:

.. code-block:: none

 /path/to/imsi-config/imsi_version_requirements.json doesn't exist! This is likely because your repo hasn't been setup to work with Y.X. Please update your config files or use an older version of imsi.

where ``Y.X`` would be replaced with the ``major.minor`` version associated with your active ``imsi`` environment. To alleviate
this, simply add the above noted file.

Version Mismatch
^^^^^^^^^^^^^^^^

If your ``imsi-config`` directory was setup to work with an older version of ``imsi``, than the active ``imsi`` environment, you will see

.. code-block:: none

 ValueError: IMSI VERSION MIS-MATCH! Your source repo's config filess are setup to use
     -> Y.X.* <-
 But you are using
     -> Z.N.M <-
 the Major and Minor version must match!

 See https://imsi.readthedocs.io/en/main/config_breaking_changes.html for more information.

where ``Y.X.*`` will be replaced with what your configuration files were setup to use (from the version requirements file) and
``Z.N.M`` will be replaced by the active ``imsi`` version.

When users encounter the above version mismatch error, they should first assess the future of their config files:

* is it a one off test where you wish to reproduce old behaviour? Or
* do you plan on continuing to develop/use these configs?

**If a one off test to reproduce old behaviour**, using an old version of ``imsi`` is likely the best course of action. For
*centrally installed environments*, the recommended practice is to install multiple versions in the same location *with the*
*version string in the environment name*. As such, users are encouraged to check the enviroment path to see if there is
already an installed version to suit their needs. If the required version is not present, users are guided to the
`installation guidance <https://imsi.readthedocs.io/en/main/readme.html#installation>`_ for ``imsi`` in order to easily
build an environment of the desired version.

**If the plan is to keep developing/using these configs**, the best course of would be to refer to the
:ref:`config breaking changes <Configuration Breaking Changes>` section for guidance on what updates are required.

Configuration Breaking Changes
------------------------------

0.3 to 0.4
^^^^^^^^^^

ISO Durations and More Explicit Date Units
""""""""""""""""""""""""""""""""""""""""""
To help better handle durations in the ``imsi`` backend and downstream utilities, ``0.4`` now expects durations in ISO 8061 format, i.e.

.. code-block::

   P12MS

instead of the previous

.. code-block::

   12MS

where ``P`` stands for "period". The affected duration variables are generally contained in the sequencing configuration files, or under
the ``sequencing`` portion of the dictionaries. For example, say this was main sequencing file:

.. code-block:: json

    {
        "sequencing" :{
            "run_dates" : {
                "comment" : "times will be filled from experiment",
                "run_start_time" : "{{start_time}}",
                "run_stop_time" : "{{end_time}}",
                "run_segment_start_time" : "{{start_time}}",
                "run_segment_stop_time" : "{{end_time}}",
                "model_chunk_size" : "12MS",
                "model_internal_chunk_size" : "12MS",
                "postproc_chunk_size" : "12MS"
            }
        }
    }

the diff on the file should be:

.. code-block:: diff

    diff --git a/CONFIG/imsi-config/sequencing/imsi-sequencing-config.json b/CONFIG/imsi-config/sequencing/imsi-sequencing-config.json
    index 605ad1e73..9cd3d6088 100644
    --- a/CONFIG/imsi-config/sequencing/imsi-sequencing-config.json
    +++ b/CONFIG/imsi-config/sequencing/imsi-sequencing-config.json
    @@ -6,9 +6,9 @@
                 "run_stop_time" : "{{end_time}}",
                 "run_segment_start_time" : "{{start_time}}",
                 "run_segment_stop_time" : "{{end_time}}",
    -            "model_chunk_size" : "12MS",
    -            "model_internal_chunk_size" : "12MS",
    -            "postproc_chunk_size" : "12MS"
    +            "model_chunk_size" : "P12MS",
    +            "model_internal_chunk_size" : "P12MS",
    +            "postproc_chunk_size" : "P12MS"
            }
        }
    }

Now its worth noting that there are likely downstream effects that your codes will need to be adapted to. Notably:

* if your codes relies on internal looping of the model, within the model job, note that the file containing the internal dates is now named ``model_inner_loop_start-stop_dates`` instead of the previous ``model_execution_loop_start-stop_dates``
* the main date variables will now adhere to the following syntax, ``YYYY-MM-DDTHH:MM:SS``, matching the ``iso861`` standard. As such, if your scripting is using these variables beyond simple comparisons, you'll need to account for the addition of the internal ``T`` as opposed to the previous space.
* some chunk size variables in the scripting implicitly assumed they were using months, i.e. ``POSTPROC_CHUNK_SIZE``, ``MODEL_INTERNAL_CHUNK_SIZE``, ``MODEL_CHUNK_SIZE``. These variables are now produced with ``_MONTHS`` appended to the end. As such, if your scripting uses these vars, they need to be updated.


The exact nature of these updates depends on your specific code-base, but as an example, here are some example diffs made to account for this:

.. code-block:: diff

	diff --git a/CONFIG/imsi-config/lib/pre_nemo_imsi.sh b/CONFIG/imsi-config/lib/pre_nemo_imsi.sh
	index 2ae75d0d9..19bcfdef4 100644
	--- a/CONFIG/imsi-config/lib/pre_nemo_imsi.sh
	+++ b/CONFIG/imsi-config/lib/pre_nemo_imsi.sh
	@@ -43,4 +43,4 @@ if [[ "$chunk_start_date" != "$run_start_date" ]]; then
	 fi

	 # update counters
	-update_nemo_counters start_date=${chunk_start_YYYY}-${chunk_start_MM}-${chunk_start_DD} stop_date=${chunk_stop_YYYY}-${chunk_stop_MM}-${chunk_stop_DD} nemo_timestep=3600 ref_date=${run_start_date% *} namelist_file=namelist
	+update_nemo_counters start_date=${chunk_start_YYYY}-${chunk_start_MM}-${chunk_start_DD} stop_date=${chunk_stop_YYYY}-${chunk_stop_MM}-${chunk_stop_DD} nemo_timestep=3600 ref_date=${run_start_date%T*} namelist_file=namelist

or

.. code-block:: diff

    diff --git a/maestro-suite/default-imsi/modules/model/model_loop/model_run.tsk b/maestro-suite/default-imsi/modules/model/model_loop/model_run.tsk
    index e4b3a6e0..637cff2c 100644
    --- a/maestro-suite/default-imsi/modules/model/model_loop/model_run.tsk
    +++ b/maestro-suite/default-imsi/modules/model/model_loop/model_run.tsk
    @@ -5,7 +5,7 @@ source ${CANESM_SRC_ROOT}/CCCma_tools/tools/CanESM_shell_functions.sh

     # This dates file would have been generated by imsi during setup/config
     # and contains all the chunk start/stop dates
    -internal_dates_file=${WRK_DIR}/config/model_execution_loop_start-stop_dates
    +internal_dates_file=${WRK_DIR}/config/model_inner_loop_start-stop_dates
     readarray -t chunk_start_stop_dates < "$internal_dates_file"

     # This loop goes through all dates in the file, and checks if chunk dates are within the range
    diff --git a/tools/CanESM_shell_functions.sh b/tools/CanESM_shell_functions.sh
    index f120f372..69f163ab 100644
    --- a/tools/CanESM_shell_functions.sh
    +++ b/tools/CanESM_shell_functions.sh
    @@ -1422,7 +1422,7 @@ function get_list_of_cmorized_netcdf_files(){
     # systems in parallel. The older ones should be retired once possible.
     #NCS July 2024

    -iso8061_date_format_regex='^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$'
    +iso8061_date_format_regex='^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$'

     function get_start_stop_times_from_file_by_index() {
         # Read start and stop dates from a file by index (linenumber), using zero indexing
    @@ -1464,7 +1464,7 @@ function split_date(){
         local input_date
         local input_date_array
         local local_date_format_regex
    -    local_date_format_regex='^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$' # YYYY-MM-DD HH:MM:SS
    +    local_date_format_regex='^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$' # YYYY-MM-DD HH:MM:SS
         input_date=$1

         if [ -z "$input_date" ]; then
    @@ -1472,11 +1472,11 @@ function split_date(){
             return 1
         fi
         if ! [[ $input_date =~ $local_date_format_regex ]]; then
    -        echo "split_date expects dates as YYYY-MM-DD HH:MM:SS" >&2
    +        echo "split_date expects dates as YYYY-MM-DDTHH:MM:SS" >&2
             return 1
         fi

    -    IFS='-: ' read -r year month day hour minute second <<< "$input_date"
    +    IFS='-: T' read -r year month day hour minute second <<< "$input_date"
         echo "$year $month $day $hour $minute $second"
     }

    ...

    diff --git a/maestro-suite/default-imsi/modules/postproc/rebuild_loop/rebuild_ocean_tiles.tsk b/maestro-suite/default-imsi/modules/postproc/rebuild_loop/rebuild_ocean_tiles.tsk
    index 2a2352b8..134f83d8 100644
    --- a/maestro-suite/default-imsi/modules/postproc/rebuild_loop/rebuild_ocean_tiles.tsk
    +++ b/maestro-suite/default-imsi/modules/postproc/rebuild_loop/rebuild_ocean_tiles.tsk
    @@ -4,7 +4,7 @@ if (( with_rbld_nemo == 1 )); then
         #~~~~~~~~~~~~~~~~~~~~~~
         # Set static variables
         #~~~~~~~~~~~~~~~~~~~~~~
    -    months_gcm=${MODEL_INTERNAL_CHUNK_SIZE} # defines how big the model chunk size was
    +    months_gcm=${MODEL_INTERNAL_CHUNK_SIZE_MONTHS} # defines how big the model chunk size was
     
         #~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
         # Check if we need to rebuild the initial restart files
    @@ -15,7 +15,7 @@ if (( with_rbld_nemo == 1 )); then
             echo "Rebuilding ocean tiles from the initial restart"
             (
                 canesm_nemo_rbld_save_hist=${canesm_nemo_rbld1st_save_hist};    \
    -            mon=$(( run_start_month - MODEL_INTERNAL_CHUNK_SIZE + 12 ));    \
    +            mon=$(( run_start_month - MODEL_INTERNAL_CHUNK_SIZE_MONTHS + 12 ));    \
                 year=$(( run_start_year - 1 ));                                 \
                 mon=$(pad_integer $mon 2);                                      \
                 year=$(pad_integer $year 4);                                    \
    @@ -29,7 +29,7 @@ if (( with_rbld_nemo == 1 )); then
         #~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
         # Note:
         #   - we need to run the repacking for each model chunk
    -    num_model_chunks_per_post_proc=$(( POSTPROC_CHUNK_SIZE / months_gcm ))
    +    num_model_chunks_per_post_proc=$(( POSTPROC_CHUNK_SIZE_MONTHS / months_gcm ))
         int_year=${job_start_year}
         for n in $(seq ${num_model_chunks_per_post_proc}); do
             int_mon=$(( (n-1) * months_gcm + job_start_month ))

.. _sequencing-job-dir:

Sequencing: Job directives
""""""""""""""""""""""""""

The directives for a job were previously defined under batch commands in
the ``"machines"`` configuration (as``"directives"`` for a model run job
and ``"diag_directives"`` for a diagnostics/post-processing job) .
In ``0.4`` the directives are specified under the ``"sequencing"`` configuration
for the job they apply to. Specifically, under
``["sequencing"]["sequencing_flow"][{flow_name}]["jobs"][{job_name}]``, the
configuration should be defined as:

.. code-block:: json

    {
        "sequencing": {
            "sequencing_flow": {
                "sample-flow-model1-site1": {
                    // ...
                    "jobs": {
                        "jobA":
                            // ...
                            "resources": {
                                // ...
                                "machine": "machine-A",
                                "wallclock": "180"
                                "queue": "development",
                                "directives": [
                                    // specific resource directives, scheduler-specific
                                    // eg for qsub:
                                    "-q development",
                                    "-j oe",
                                    "-l walltime=03:00:00"
                                ]
                            }
                        }
                    }
                }
            }
        }
    }

.. WARNING::

    Users must manually configure the ``"directives"``.
    They are not automatically generated from the other parameters under ``"resources"``,
    even if defined for the same job.

.. NOTE::

    ``"directives"`` are required when using the imsi ``iss`` sequencer; they
    are ignored when using ``maestro``.


ISS Configuration Changes
"""""""""""""""""""""""""

In ``0.4``, the configuration, CLI tooling, and downstream files generated by the
imsi Simple Sequencer (``iss``) were significantly updated. Notably, this was done
so that ``iss`` can handle an n-to-1 ratio of loop between jobs (rather than simply 1-to-1).

For ``iss``, the following is required for the imsi configuration files:

1. Batch job directives for each job in an ``iss`` flow are defined under the
   ``"sequencing"`` configuration, as described in :ref:`sequencing-job-dir`.

2. Job names must match exactly ``"model"`` and/or ``"postproc"``. Experiments set up
   through imsi using ``iss`` are limited to only these job names (``job_name``) across the
   configuration files (this is due to an underlying assumption that there are only two
   main job loops through the imsi infrastructure in the current version of imsi).
   These specific job names must be used under:

   - ``["sequencing"]["sequencing_flow"][{flow_name}]["jobs"][{job_name}]``
   - ``["sequencing"]["sequencers"]["iss"][{model_config}][{flow_name}]["flow_definitions"][{job_name}]`` (new)
   - ``["sequencing"]["sequencers"]["iss"][{model_config}][{flow_name}]["flow"][{job_name}]`` (new)

   The latter two are further illustrated in (3).

.. NOTE::
    It is possible to add more jobs for the ``iss`` outside of the imsi workflow; the details
    are not covered here.

3. Additional flow information under ``["sequencing"]["sequencers"]["iss"]`` that
   define the (user-provided) scripts that each job loop will use (under
   ``["flow_definitions"]``), and how the jobs should be run (under ``"flow"``).

   For illustration, earlier versions of the ``"sequencing"`` config for ``iss`` was:

   .. code-block:: json

    {
        "sequencing": {
            "sequencers" : {
                "iss" : {
                    // ...
                    "baseflows" : {
                        "modelmode" :{
                            "sample-flow-model1" : {
                                "model_run_script": "/path/to/model_job_script.sh",
                                "diagnostic_run_script": "/path/to/diag_job_script.sh"
                            }
                        }
                    }
                }
            }
        }
    }

   In ``0.4``:

   .. code-block:: json

    {
        "sequencing": {
            "sequencers" : {
                "iss" : {
                    // ...
                    "baseflows" : {
                        "modelmode" :{
                            "sample-flow-model1" : {
                                "flow_definitions": {
                                    "model": "/path/to/model_job_script.sh",
                                    "postproc": "/path/to/diag_job_script.sh"
                                },
                                "flow" : {              // new
                                    "model": {
                                        "submit_next": 1,
                                        "submit_dependents_on_complete": 1
                                    },
                                    "postproc": {
                                        "submit_next": 1,
                                        "depends_on" : {"model": "END"}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

..

    The definition of how jobs relate to each other are specified under ``"flow"`` using
    the ``"depends_on"`` key. The keys ``"submit_next"`` and ``"submit_dependents_on_complete"``
    are optional (and can be changed in downstream files).

The above configuration changes in imsi configuration json files also impact
the format and contents of the ``iss`` configuration file
(``./{runid}/sequencer/.iss.json``).