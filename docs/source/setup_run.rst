
Environment Setup
-----------------
Prior to doing anything, you must clone the repository! To do so run 

.. code-block:: bash

    git clone --recursive -b pycmor git@gitlab.science.gc.ca:CanESM/ncconv.git

Now, in order to actually run the desired code, you need to create an :code:`anaconda`
environment; luckily a script has been developed to do this in one step. Assuming 
you have access to :code:`anaconda`, all you have to do is run

.. code-block:: bash

    ncconv/pycmor/env-setup.sh

and once this is completed, you will have access to the :code:`anaconda` :code:`py2_cmor_v1` 
environment, which can be activated via

.. code-block:: bash

    source activate py2_cmor_v1

If something strange occurred during the install and the environment needs to be recreated, 
you can run

.. code-block:: bash

    ncconv/pycmor/env-setup.sh  -f

which will first remove the existing environment, and then create a new one.

Running
-------

.. warning::

    before running a conversion, it is worth noting that the :code:`HEAD` of the :code:`pycmor` 
    branch is considered "bleeding edge", and is therefore not garunteed to work as expected. 
    As a result, it is recommended that users make use of a tagged version of :code:`pycmor`.
    To get a list of tags, run :code:`git tag` within the repository, and then 
    :code:`git checkout TAGNAME`, where :code:`TAGNAME` is the most recent tag.

Running :code:`pycmor` is as simple as following these steps

1. After cloning the repo and activating the :code:`py2_cmor_v1` environment, navigate into the 
   top level of the repo, and configure/setup a working directory by executing

    .. code-block:: bash
        
        pycmor/config-pycmor
   
   and navigate into the resulting directory.

.. warning:: 
    
    when using the :code:`pycmor` code to execute a conversion, the working directories
    are known to take up considerable amounts of disc space, so it is therefore recommended 
    that you set up a working directory in a location with significant storage,
    like :code:`$RUNPATH` or better yet, :code:`$CCRNTMP`.

    The above :code:`config-pycmor` script can be ran from any where, and will set up 
    the working directory in what ever directory it is called from. Another option
    is to explicity tell it where you want to set up the directory, by providing it
    as an argument, i.e: :code:`/path/to/config-pycmor /path/to/my/dir`

2. run :code:`source path_export.sh`, which adds necessary locations to your :code:`$PATH` variable
3. open :code:`callcp.sh`, and edit the following to satisfy your needs:

  * :code:`runid` -> CCCma runid of the desired run
  * :code:`user`  -> the user account used to run the afformentioned :code:`runid`
  * :code:`chunk` -> the desired date range in :code:`YYYY_YYYY` format
  * :code:`outpath` -> the directory where the :code:`CMIP6` output directory will be created
  * :code:`cmor_table` -> the CMOR table of interest
  * **instead of the entire table, if you wish to limit the conversion to a subset of variables**, 
    add :code:`-c 'var1 var2 var3 ...'` to the :code:`pycmor.py` call.

4. finally run :code:`./callcp.sh` to launch the conversion.

Inspecting the Log Files
------------------------
After running a conversion, :code:`pycmor` produces a large amount of log files that can be inspected
to see how the conversion progressed, below is a list of potential log files, along with a brief 
description of what is contained in each:

* :code:`pycmor-driver-log_RUNID_CMORTABLE.log`:
   
   * This file captures *most* of the output produced by the code and general gives a short message about 
     what happened for each variable. This file is written sequentially and can be quite large/hard to parse, 
     but the most important information comes at the end, where a stats section is output that informs the 
     user about things like how many variables were converted successfully, or how many failed in 
     optional decks.

* :code:`pycmor_logs/CMORTABLE/`:
  
  Files created in this directory contains more detailed and organized information about failed conversions.
  A good practice would be to :code:`grep` through these logs in order to find which contains information
  on the variable of interest.

   * :code:`table_def_errors.log`
   
      * lists the variables that failed out due because the :code:`CCCma TS var name` field was empty, or 
        an unrecognized :code:`modeling_realm` was noted.

   * :code:`optional_deck_errors.log`

      * lists variables that failed out due to errors in executing optional decks - also provides error 
        output to help guide the user.

   * :code:`cmor_errors.log`

      * lists variables that failed within :code:`CMOR` routines and provides the :code:`CMOR` output. 
        Note that this output is generally pretty generic, and users are encouraged to look at the 
        ``stderr``/``stdout`` from ``CMOR`` for additional information, which will typically be sent to 
        files within ``./cmor_logs/CMORTABLE/``. 

   * :code:`not_found.log`
    
      * lists variables where the input files couldn't be found.

   * :code:`nodiag_nocheck.log`
     
      * lists variables with nothing in the :code:`CCCma diag file` column, yet with no confirmation 
        text in :code:`CCCma check`.

   * :code:`pycmor_errors.log`

      * lists variables that broke due to non :code:`CMOR` exceptions, and the error text/traceback associated
        with them. These errors are often associated with software problems internal to :code:`pycmor` itself. 
        Users are encouraged to view these logs, but if they can't make heads or tails of it, they should 
        contact someon on the :code:`pycmor` development team.

* :code:`cmor_logs/CMORTABLE/`:

   * individual log files, produced by the :code:`CMOR` software, for each variable that caused an 
     exception or warning within :code:`CMOR` routines.

     .. note:: 

        These files are only produced if the used ``pycmor.py`` sets ``use_cmorvar_logfile = True`` in 
        its call to ``table_utils.convert_table()``. If this is not the case, the ``stderr``/``stdout`` 
        for ``CMOR`` will be written to the users ``stderr``/``stdout``.
