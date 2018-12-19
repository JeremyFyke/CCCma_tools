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
import os
import glob
import nmor
import traceback

def parse_varsheet(filename, cmor_table):
    """ parse the spreadsheet and do some munging to extract only rows with variables.
     
        This is pretty hacky and should be replaced with json tables which can be stored
        reasonably in git, unlike the binary spreadsheet.
    """
    wb = xp.load_workbook(filename, read_only=True, data_only=True)
    tab=wb[cmor_table] # example using Omon
    allrows=[[c.value for c in row] for row in tab.rows]
    tabrows = [row for row in allrows if len(row) >5 and row[0] is not None and 'CMOR' not in row[0] and row[6] is not None and row[7] is not None]
    return wb, tabrows

def convert_table(rowsvar, runid, cmor_table, datapath, cmorvars=None):
    """Loops over variables in a CCCma variable table and convert them
    
    Inputs:
        rowsvar    (list) : list structure of the table, as returned by parse_varsheet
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
    notfound=0
    hardfail=0
    nrows=0

    # We (optionally) only want to process the variables listed in the
    # cmorvars argument (default is to do all). To achieve this, create
    # a generator with only the rows containing 'cmorvars', if it is defined
    if cmorvars:
        print cmorvars
        rowsvar = (row for row in rowsvar if str(row[0]) in cmorvars)

    # Loop over each row in the table/generator, and try to do the CMORization
    for row in rowsvar:
        nrows+=1 # increment stats

        # Figure out which filename to look for and find it on disk
        diagfile=row[7].replace(' ','').lower() # saved files are lowercase
        tsvarname=row[6].replace(' ', '')       # invalid assumption that there is only one var per cell.
 
       # At this point add functionality to i. parse multiple var names and ii. run the
       # optinal pre-processing deck. Also modify the below so that both NEMO and AGCM files
       # will be found. (NCS).

       fn='sc_{runid}_*_{diagfile}_{tsvarname}.nc*'.format(runid=runid, 
                                                            diagfile=diagfile,
                                                            tsvarname=tsvarname.lower())
        fp=os.path.join(datapath, fn)
        found_ts_files=glob.glob(fp) # location on disk of any matched

        # Control prints to stdout
        print '\n\n\n'
        print ' '
        print '****************************************************************'
        print ' '  
        print "Working on", row[0], tsvarname

        if found_ts_files:
        # If the ts file was found, try to CMORize it, catching exceptions
            print found_ts_files[0] 
            try:
            # This try-except block will print any errors
            # but prevent the code from stopping due to an
            # error in one variable

                # call nemo_to_cmor with args from the variable table
                nmor.nemo_to_cmor('CMIP6_' + cmor_table + '.json', 
                             str(row[0]), 
                             str(row[8]),
                             found_ts_files[0],
                             str(tsvarname), 
                             positive='down',)
#                             ccchistory=str(row[9]),
#                             ccccomment=str(row[11])
#                            )

            except Exception as exc:
                print traceback.format_exc()
                print exc
                logfile.write("CMOR exception on " + row[0] + "\n\n")
                hardfail+=1
        else:
            # the ts file was not found on disk, so log this.
            logfile.write("TS file not found for " + row[0] + "\n\n")    
            notfound+=1

    stats='\n-----------------------------------------\n'
    stats+='nrows:      {nrows}\n'.format(nrows=nrows)
    stats+='not found:  {notfound}\n'.format(notfound=notfound) 
    stats+='hard fails: {hardfail}\n'.format(hardfail=hardfail)
    logfile.write(stats)
    logfile.close()


