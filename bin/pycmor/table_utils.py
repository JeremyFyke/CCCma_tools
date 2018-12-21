""" Parse the CCCma CMIP6 variable tables (spreadsheet) for use in CMORization   
    Loop over rows in the table and call conversion functions.

    NCS 12/2018

    TO DO:
    ------

    - move from spreadsheet to json for storing values.
    - implement parsing of experiment table and modification of cccma_user_input.json for each run/variable
    - generalize to AGCM vars and improve coding
    - implement execution of "optional deck", including processing of mulitple variables into one.
"""

import openpyxl as xp
import json
import os
import glob
import nmor
import traceback
import subprocess

def get_vartab(vtabdir, cmor_table):
    """ 
        load the desired variable json table
    """
    # get table
    table_fl    = "CMIP6_{}.json".format(cmor_table)
    table_pth   = os.path.join(vtabdir,table_fl)
    with open(table_pth) as jsf:
        table = json.load(jsf)
    return table

def convert_table(tab_dat, runid, cmor_table, datapath, cmorvars=None):
    """Loops over variables in a CCCma variable table and convert them

    Inputs:
        tab_dat    (dict) : nested dict containing dict for each variable row in the table
        runid      (str)  : the runid being converted
        cmor_table (str)  : the cmor table to process
        datapath   (str)  : the path location to timeseries data
        cmorvars   (list) : optional list of cmor variable names to process
    
    Outputs:
        stderr/stdout from CMOR
        A logfile detailing failures & stats with prefix 'pycmore-driver-log_'.
    """

    # Open a logfile, and ints for stats on failures
    logfile= open('pycmor-driver-log_' + runid + '_' + cmor_table + '.log',"w")
    diagf_ndef=0
    notfound=0
    hardfail=0
    nrows=0

    # We (optionally) only want to process the variables listed in the
    # cmorvars argument (default is to do all). To achieve this, create
    # a generator with only the rows containing 'cmorvars', if it is defined
    if cmorvars:
        tab_dat = { var : tab_dat[var] for var in cmorvars }

    # Loop over each row in the table, and try to do the CMORization
    for var, row in tab_dat.iteritems():
        # skip '_metadata_' row
        if var == '_metadata_': continue
        nrows+=1
        # Figure out which filename to look for and find it on disk
        #   - note: saved files in lowercase
        diagfile=row['CCCma diag file']
        if diagfile:
            diagfile = diagfile.replace(' ','').lower() 
        else:
            logfile.write("Diag file not defined for {}\n\n".format(var))
            diagf_ndef += 1
            nrows -= 1 
            continue

        # At this point add functionality to read AGCM/NEMO files and
        # call the optional deck.

        # Get TS variable names. There might be one or more, in which case
        # they should be processed by an optional deck.
        tsvars=row['CCCma TS var name'] 
        print tsvars      
        print row['modeling_realm']

        # Simple, invalid assumption of 1 TS name per row. Also name
        # defined below as fn is only valid for NEMO.
        tsvarname=row['CCCma TS var name'].replace(' ', '')
        fn='sc_{runid}_*_{diagfile}_{tsvarname}.nc*'.format(runid=runid, 
                                                            diagfile=diagfile,
                                                            tsvarname=tsvarname.lower())
 
        fn='sc_{runid}_*_{diagfile}_{tsvarname}.nc*'.format(runid=runid, 
                                                            diagfile=diagfile,
                                                            tsvarname=tsvarname.lower())
        print row['modeling_realm']
        # find the timeseries file
        fp=os.path.join(datapath, fn)
        found_ts_files=glob.glob(fp) # location on disk of any matched

        # find the NEMO mesh mask file
        # mc_rc2-hist-002_2014_m01_mesh_mask.nc 
        fn='mc_{runid}_*_mesh_mask.nc*'.format(runid=runid, 
                                               diagfile=diagfile,
                                               tsvarname=tsvarname.lower())
        fp=os.path.join(datapath, fn)     
        gridpath=glob.glob(fp)
        if gridpath:
            gridpath=gridpath[0] 
        else:
            logfile.write("Could not find NEMO mesh mask file: " + fp)
 
        # Control prints to stdout
        print '\n\n\n'
        print ' '
        print '****************************************************************'
        print ' '  
        print "Working on", var, tsvarname

        if found_ts_files:
        # If the ts file was found, try to CMORize it, catching exceptions
            print found_ts_files[0] 
            try:
            # This try-except block will print any errors
            # but prevent the code from stopping due to an
            # error in one variable

                # call nemo_to_cmor with args from the variable table
                nmor.nemo_to_cmor('CMIP6_' + cmor_table + '.json', 
                             str(var), 
                             str(row['CCCma units']),
                             found_ts_files[0],
                             str(tsvarname),
                             gridpath,
                             positive='down',
                             ccchistory=str(row['CCCma optional deck']),
                             ccccomment=str(row['CCCma comment'])
                            )

            except Exception as exc:
                print traceback.format_exc()
                print exc
                logfile.write("CMOR exception on " + var + "\n\n")
                hardfail+=1
        else:
            # the ts file was not found on disk, so log this.
            logfile.write("TS file not found for " + var + "\n\n")    
            notfound+=1

    stats='\n-----------------------------------------\n'
    stats+='undefined diag files:           {diagf_ndef}\n\n'.format(diagf_ndef=diagf_ndef)
    stats+='nrows with defined diag files:  {nrows}\n'.format(nrows=nrows)
    stats+='not found:                      {notfound}\n'.format(notfound=notfound) 
    stats+='hard fails:                     {hardfail}\n'.format(hardfail=hardfail)
    logfile.write(stats)
    logfile.close()


