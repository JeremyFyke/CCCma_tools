""" Parse the CCCma CMIP6 variable tables (spreadsheet) for use in CMORization
    Loop over rows in the table and call conversion functions.

    NCS 12/2018

    TO DO:
    ------

    - add variable specific modifications to 'create_user_table'
    - add branch time field consideration to 'set_exp_info'
    - generalize to AGCM vars and improve coding
    - implement execution of "optional deck", including processing of mulitple variables into one.
"""

import json
import re
import os
import glob
import nmor
import amor
import shutil
import traceback
import subprocess
import datetime
import cftime
import xarray as xr
import cmor
def get_vartab(vtabdir, cmor_table):
    """
        load the desired variable json table

        Inputs:
            vtabdir     (str)   : absolute path of directory containing the variable json tables
            cmor_table  (str)   : cmor table identifier

        Outputs:
            table       (dict)  : dictionary containing the desired variable table data
    """
    # get table
    table_fl    = "CMIP6_{}.json".format(cmor_table)
    table_pth   = os.path.join(vtabdir,table_fl)
    with open(table_pth) as jsf:
        table = json.load(jsf)
        print 'Loaded json table: ' + table_pth
    return table

def convert_table(tab_dat, runid, cmor_table, chunk, cmorvars=None, nemo_mesh_mask_file='nemo_mesh_mask_rc3.nc',
                    use_cmorvar_logfile=False, outpath='output'):
    """Loops over variables in a CCCma variable table and convert them

    Inputs:
        tab_dat             (dict)  : nested dict containing dict for each variable row in the table
        runid               (str)   : the runid being converted
        cmor_table          (str)   : the cmor table to process
        cmorvars            (list)  : optional list of cmor variable names to process
        nemo_mesh_mask_file (str)   : The name of a saved nemo mesh mask file to use.
        use_cmorvar_logfile (bool)  : if set to True, stores individual CMOR logs in 'cmor_logs' directory

    Outputs:
        stderr/stdout from CMOR
        A logfile detailing failures & stats with prefix 'pycmore-driver-log_'.
    """

    #=================
    # General Preamble
    #=================
    # All ocean/NEMO related realms
    orealms=['ocean', 'seaIce', 'ocnBgchem', 'ocean seaIce',
             'seaIce ocean']
    
    # All AGCM related realms
    arealms=['atmos', 'land', 'atmos land',
             'landIce', 'land landIce', 'landIce land', 
             'aerosol']


    #-- define log dirs and files
    pycmor_logfile  = 'pycmor-driver-log_{}_{}.log'.format(runid,cmor_table)
    pycmor_logfile  = open(pycmor_logfile,"w")
    pycmorlog_dir   = 'pycmor_logs'                                 # directory containing pycmor logs
    cmorlog_dir     = 'cmor_logs'                                   # directory containing cmor logs
    pycmorlogtab_dir    = os.path.join(pycmorlog_dir,cmor_table)    # table specific pycmor logs
    cmorlogtab_dir      = os.path.join(cmorlog_dir,cmor_table)      # table specific cmor logs

    #-- init stats and dictionaries/lists to log what happens
    tbl_def_err     = 0             # includes unknown realms and no TS var defined
    diagf_ndef      = 0             # no diagfile in the table
    ndiag_ncheck    = 0             # no diagfile AND no 'CCCma Check' text
    optdeck_pbl     = 0             # optional deck problems
    notfound        = 0             # input file not found by 'access'
    cmorfail        = 0             # CMOR exception raised
    pycmorfail      = 0             # pycmor exception raised
    attpt_conv      = 0             # attempted conversions
    no_excpt        = 0             # conversions completed with no exceptions
    notfound_vars       = []
    ndiag_ncheck_vars   = []
    tbl_def_err_vars    = {'log_name' : 'table_def_errors', 'vars': {}}
    optdeck_pbl_vars    = {'log_name' : 'optional_deck_errors', 'vars': {}}
    cmorfail_vars       = {'log_name' : 'cmor_errors', 'vars' : {}}    
    pycmorfail_vars     = {'log_name' : 'pycmor_errors', 'vars' : {}}

    #-- create clean log dirs for this table
    if os.path.isdir(pycmorlogtab_dir):
        old_logs = os.listdir(pycmorlogtab_dir)
        for f in old_logs: os.remove(os.path.join(pycmorlogtab_dir,f))
        os.rmdir(pycmorlogtab_dir) 
    os.makedirs(pycmorlogtab_dir)
        
    if use_cmorvar_logfile:
        if os.path.isdir(cmorlogtab_dir): 
            old_logs = os.listdir(cmorlogtab_dir)
            for f in old_logs: os.remove(os.path.join(cmorlogtab_dir,f))
            os.rmdir(cmorlogtab_dir) 
        os.makedirs(cmorlogtab_dir)

    amor.logfile = os.path.join(amor.logfile_dir, 'amor_' + cmor_table + '.log') 
    if os.path.exists(amor.logfile):  
        remove_previous_logfile = True
        rename_previous_logfile = not True
        if remove_previous_logfile:
            os.system('rm ' + amor.logfile)  # remove previous amor.py logfile if it exists
        elif rename_previous_logfile:
            filestat = os.stat(amor.logfile)
            #ts = filestat.st_mtime # UTC
            ts = filestat.st_ctime # local time
            os.system( 'mv ' + amor.logfile + ' ' + amor.logfile + '_' + datetime.datetime.utcfromtimestamp(ts).strftime('%Y-%m-%d_%H:%M:%S') )

    # -- if given, limit the table data to variables in cmorvars,
    #       else consider entire table
    if cmorvars:
        tab_dat = { var : tab_dat[var] for var in cmorvars }

    #-- remove _metadata_ row
    if '_metadata_' in tab_dat: tab_dat.pop('_metadata_')
    num_vars_to_convert = len(tab_dat)
    print("Attempting to convert {} variables from CMOR table {}".format(num_vars_to_convert, cmor_table))

    #-- find and open the NEMO mesh mask file
    if not os.path.exists(nemo_mesh_mask_file):
        result = access_file(nemo_mesh_mask_file, pycmor_logfile)
        if result == 1:
            # The file was not accessed successfully.
            print('failed to access {}'.format(nemo_mesh_mask_file))
    nemo_grid = xr.open_dataset(nemo_mesh_mask_file)
    # Here we don't strip out the last z level because it is necessary to calculate the correct cell bound
    # for the depth cordinate
    nemo_grid = nmor.strip_extra_row_cols(nemo_grid, has_x = True, has_y = True, has_z = False)

    #===============
    # Variable loop
    #===============
    #   - iterator is sorted to perserve alphabetical order
    for var, row in sorted( tab_dat.iteritems() ): 

        #==================
        # Variable Preamble
        #==================
        print('\n\n')
        print(' ')
        print('****************************************************************')
        print(' ')
        print("Working on CMOR variable: {}".format(var))

        modeling_realm = row['modeling_realm']  # realm of the current variable

        if True:
            if 'DREQ' in modeling_realm and 'TWIKI' in modeling_realm:
                # where the spreadsheet has something like "DREQ: landIce, TWIKI: landIce land", just use the dreq value
                # eventually we should just remove mention of the TWiki values
                # for now just correct it here (14jan.19)
                modeling_realm = modeling_realm.split(',')[0].strip('DREQ: ')

        attpt_conv    +=1

        # -- initiate CMOR log file 
        if use_cmorvar_logfile:
            # define variable specific log file
            cmor_logfile = "{}_cmor.log".format(var)
            cmor_logfile = os.path.join(cmorlogtab_dir, cmor_logfile)
        else:
            # print CMOR warnings and errors to stdout
            cmor_logfile = None

        #--- Check for presence of diagfile
        diagfile=row['CCCma diag file']
        if diagfile:
            diagfile = diagfile.strip().lower()
        else:
            # check if there is a value for 'CCCma check'
            #   - check for None type, empty string, or '?'
            if not row['CCCma check'] or not row['CCCma check'].strip() or row['CCCma check'].strip() == '?':
                logtxt          =  "Diag file not defined for {} (Priority {:.0f}) and no confirmation text in 'CCCma Check'\n".format(var,row['priority'])
                logtxt         += "\tAre we providing this variable?\n"
                ndiag_ncheck   += 1
                ndiag_ncheck_vars.append(var)
            else:
                logtxt = "Diag file not defined for {} (Priority {:.0f}). 'CCCma Check': {}\n".format(var,row['priority'],row['CCCma check'])

            # update stats and skip
            pycmor_logfile.write("{}\n".format(logtxt))
            diagf_ndef  += 1
            attpt_conv  -= 1
            continue

        #--- Check for CCCma time series name
        if row['CCCma TS var name'] and row['CCCma TS var name'].strip():
            # Get TS variable names from the variable table. There might be one
            # or more, in which cas they should be processed by an optional deck.
            tsvars      = row['CCCma TS var name'].split(' ')
            tsvars      = list(filter(None, tsvars))         # remove empty strings.
            tsvars_L    = [ v.lower() for v in tsvars ]      # lower case needed in order to access files.
        else:
            # update stats and skip
            logtxt       = "TS var name not defined for {} (Priority {:.0f})\n".format(var,row['priority'])
            tbl_def_err_vars, tbl_def_err = log_error(logtxt,tbl_def_err,var,tbl_def_err_vars,pycmor_logfile)
            attpt_conv  -= 1
            continue

        #===========================================================
        # Configure/Run optional deck (if needed) and set input file
        #===========================================================
        pfx         = 'sc_{runid}_{chunk}'.format(runid=runid,chunk=chunk)
        diagfiles   = diagfile.split(" ") 
        optdeck     = row['CCCma optional deck'].strip() if row['CCCma optional deck'] else None # The CCCma deck
        out         ='derived'           # Output suffix


        if optdeck:
            if 'plev' in optdeck:
                # Ignore an optional deck if it's not needed.
                # Put this here for pressure levels selection because amor.py handles this.
                
                # Extract name of level set from the optional deck name. 
                # This depends on a consistent naming convention having been used for them.
                # I'm just basing this on what I see people have entered in the google spreadsheet. (27jan.19)
                if optdeck.startswith('plev'): 
                    level_set = 'p' + optdeck.strip('plev') # e.g. 'plev500' --> 'p500'
                elif optdeck.startswith('sel'):
                    level_set = optdeck.strip('sel')
                else:
                    assert False, optdeck

                # Get info from CMIP6 json tables 
                d_table = {}
                path_cmortables = amor.path_cmortables
                d_table['CMIP6_coordinate'] = amor.get_table_info('CMIP6_coordinate', path_cmortables) # get contents of CMIP6_coordinate.json as a python dict
                z_grids =    amor.get_requested_z_grids( d_table['CMIP6_coordinate'] )
                d_levs_req = amor.get_requested_levels(  d_table['CMIP6_coordinate'] )

                cmorvar = str(var)
                cmortable = 'CMIP6_' + cmor_table
                d_table[cmortable] = amor.get_table_info(cmortable, path_cmortables)
                # Dimensions requested for this variable, according to the CMIP6 json tables:
                dimensions = d_table[cmortable]['variable_entry'][cmorvar]['dimensions']

                # Check that name of level set was correctly extracted from the optional deck name
                assert level_set in z_grids, 'Unknown level set: ' + level_set
                
                # Check if level_set appears in the dimensions list
                if len( d_levs_req[level_set]['levels'] ) > 1:
                    assert level_set in dimensions
                    '''
                    Should level_set be in the dimensions list if it is only one level?
                    In the current google spreadsheet (27jan.19) it's not.
                    It might change in a future version, if so revise the logic here.
                    '''
                #print d_table[cmortable]['variable_entry'][cmorvar]
                #print dimensions
                print 'Not using optional deck ' + optdeck
                optdeck = None



        if optdeck:
            print "Applying optional deck: {deck}".format(deck=optdeck)

            # build argument list
            if len(diagfiles) > 1:
                # input files in multiple diag files, must send in multiple files to deck
                #   - the assumed arg format for these decks is
                #       file1 var1 file2 var2 .... fileN varN outputf
                args = [optdeck]
                for df,vr in zip(diagfiles,tsvars_L):
                    f = "{pfx}_{diagfile}_{var}".format(pfx=pfx,diagfile=df,var=vr)
                    args.extend([f,vr])
                file4cmor = "{}_mixed_{}".format(pfx,out)
                args.append(file4cmor)
            else:
                # only one diag file needed use standard prefix
                pfx += "_{diagfile}".format(diagfile=diagfile)
                args = [optdeck, pfx]
                for v in tsvars_L: args.append(v)   # add input variable - must be in list format
                args.append(out)                    # add output suffix
                file4cmor = "{}_{}".format(pfx,out) # filename of the output produced by the optional deck

            # call optional deck and verify that the output file was created
            try:
                # if previous file used by cmor has the same name, remove it
                # to ensure its not accidentally used.
                if os.path.exists(file4cmor):
                    os.system('rm ' + file4cmor)

                # Run deck, piping stdout to /dev/null
                subprocess.check_output(args, stderr=subprocess.STDOUT)
                if not os.path.exists(file4cmor):
                    logtxt = "Failed to produce output from optional deck {} for CMOR var {} (Priority {:.0f})\n".format(optdeck,var,row['priority'])
                    optdeck_pbl_vars, optdeck_pbl = log_err(logtxt,optdeck_pbl,var,optdeck_pbl_vars,pycmor_logfile)
                    continue 
            except subprocess.CalledProcessError as e:
                    logtxt  = "A non-zero exit status was returned from {} for CMOR var {} (Priority {:.0f})\n".format(optdeck,var,row['priority'])
                    logtxt += "Attempted command:\n{}\n".format(" ".join(args))
                    logtxt += "Optional Deck Output:\n{}\n".format(e.output)
                    print(logtxt)
                    optdeck_pbl_vars, optdeck_pbl = log_err(logtxt,optdeck_pbl,var,optdeck_pbl_vars, pycmor_logfile)
                    continue
            except OSError as e:
                    logtxt  = "Failed to run the optional deck {} for CMOR var {} (Priority {:.0f})\n".format(optdeck,var,row['priority'])
                    logtxt += "\tBe sure to confirm the deck is in the ncconv bin directory and is an executable\n"
                    print(logtxt)
                    print("Error output:")
                    print(traceback.format_exc())
                    optdeck_pbl_vars, optdeck_pbl = log_err(logtxt,optdeck_pbl,var,optdeck_pbl_vars, pycmor_logfile,
                                                                traceback.format_exc())
                    continue
        else: 
            # check if an optional deck SHOULD have been applied
            if not len(tsvars) == 1 or not len(diagfiles) == 1:
                # There should not be mulitple input variables or diag files without an optional deck
                logtxt  = "Multiple input variables or diag files defined for {} (Priority {:.0f}), but no optional deck.\n".format(var,row['priority'])
                logtxt += "\t input vars: {} \n\t diagfiles: {} .... skipping\n".format(" ".join(tsvars), diagfile)
                optdeck_pbl_vars, optdeck_pbl = log_err(logtxt,optdeck_pbl,var,optdeck_pbl_vars,pycmor_logfile)
                continue

            # -- set CMOR input file and access it
            pfx += "_{diagfile}".format(diagfile=diagfile)
            file4cmor = "{}_{}".format(pfx,tsvars_L[0])
            if modeling_realm in orealms: file4cmor += ".nc"
            result = access_file(file4cmor)
            if result == 1:
                # The file was not accessed successfully.
                logtxt = 'failed to access input file {} for var {} (Priority {:.0f})\n'.format(file4cmor,var,row['priority'])
                pycmor_logfile.write(logtxt) 
                print(logtxt)
                notfound += 1
                notfound_vars.append(var)
                continue

        #===============
        # Run conversion
        #===============
        #-- Ocean Realms
        if modeling_realm in orealms:
            try:
                # This try-except block will print any errors
                # but prevent the code from stopping due to an
                # error in one variable

                # Read the dataset
                vardata = xr.open_dataset(file4cmor, decode_times = False)

                # create user table and get name of generated json file
                user_f, setusertab_err = create_user_table(runid, row, outpath=outpath) 
                pycmor_logfile.write(setusertab_err)

                # call nemo_to_cmor with args from the variable table
                nmor.nemo_to_cmor('CMIP6_' + cmor_table + '.json',
                             str(var),
                             vardata,
                             str(row['units']),
                             file4cmor,
                             str(tsvars[0]),                            # first index hard coded to deal with how optional deck operations name the variable
                             nemo_grid,
                             positive='down',
                             user_f=user_f,
                             ccchistory=str(row['CCCma optional deck']),
                             ccccomment=str(row['CCCma NetCDF comment']),
                             cmor_logfile=cmor_logfile
                            )

                no_excpt += 1
                logtxt = "Converted {} without exceptions\n\n".format(var)
                pycmor_logfile.write(logtxt)

            # Handle exceptions
            except Exception as exc:
                errtxt = "{}\n{}\n".format(exc,traceback.format_exc())
                if type(exc) == cmor.CMORError:
                    logtxt = "CMOR exception on {} (Priority {:.0f})\n".format(var,row['priority'])
                    cmorfail_vars,cmorfail = log_err(logtxt,cmorfail,var,cmorfail_vars,pycmor_logfile,errtxt)
                else:
                    logtxt = "pycmor exception on {} (Priority {:.0f})\n".format(var,row['priority'])
                    pycmorfail_vars,pycmorfail = log_err(logtxt,pycmorfail,var,pycmorfail_vars,pycmor_logfile,errtxt)
                print(logtxt)
                print(errtxt)

            # close dataset, regardless if an exception occured or not
            finally:
                vardata.close()

        #-- AGCM realms
        elif modeling_realm in arealms:
            try:
            # This try-except block will print any errors
            # but prevent the code from stopping due to an
            # error in one variable

                # create user table and get name of generated json file
                user_f, setusertab_err = create_user_table(runid, row, outpath=outpath) 
                pycmor_logfile.write(setusertab_err)

                # call agcm_to_cmor with args from the variable table
                d = {
                    'cmortable'     : 'CMIP6_' + str(cmor_table) + '.json'
                ,   'cmorvar'       : str(var)

                ,   'cccunits'      : str(row['units'])
                ,   'cccts'         : str(file4cmor)
                ,   'cccvar'        : str(tsvars[0])

                ,   'positive'      : 'down'
                ,   'dimensions'    : str(row['dimensions'])
                ,   'frequency'     : str(row['frequency'])

                ,   'user_f'        : str(user_f)
                ,   'ccchistory'    : str(row['CCCma optional deck'])
                ,   'ccccomment'    : str(row['CCCma comment'])

                ,   'cmor_logfile'  : cmor_logfile
                }

                if True:
                    # should remove this later?
                    # correct info should in the spreadsheet
                    # or, the opt deck determines the units?
                    if optdeck:
                        if optdeck in ['degctok']: d['cccunits'] = 'K'

                amor.agcm_to_cmor(**d)
                no_excpt += 1
                logtxt = "Converted {} without exceptions\n\n".format(var)
                pycmor_logfile.write(logtxt)

            except Exception as exc:
                errtxt = "{}\n{}\n".format(exc,traceback.format_exc())
                if type(exc) == cmor.CMORError:
                    logtxt = "CMOR exception on {} (Priority {:.0f})\n".format(var,row['priority'])
                    cmorfail_vars,cmorfail = log_err(logtxt,cmorfail,var,cmorfail_vars,pycmor_logfile,errtxt)
                else:
                    logtxt = "pycmor exception on {} (Priority {:.0f})\n".format(var,row['priority'])
                    pycmorfail_vars,pycmorfail = log_err(logtxt,pycmorfail,var,pycmorfail_vars,pycmor_logfile,errtxt)
                print(logtxt)
                print(errtxt)

        else:
            # Don't recognize the realm
            logtxt = "Defined realm for {} (Priority {:.0f}) is unknown by pycmor: {}\n".format(var,row['priority'],modeling_realm)
            tbl_def_err_vars,tbl_def_err = log_err(logtxt,tbl_def_err,var,tbl_def_err_vars,pycmor_logfile)
            print(logtxt)

        if os.path.exists(file4cmor):
            # Move input file (diag time series file) to a subdir, just to tidy up the working dir
            #cmor_files_dir = './input_files'
            cmor_files_dir = os.path.join( os.path.split(outpath.rstrip('/'))[0], 'input' )
            if not os.path.exists(cmor_files_dir): os.makedirs(cmor_files_dir)
            os.system('mv ' + file4cmor + ' ' + cmor_files_dir)


    #===================================
    # Output stats and create final logs
    #===================================
    stats   =  '\n-----------------------------------------\n'
    stats   += 'pycmor stats:\n'
    stats   += '\tno. of variables inspected:           {num_vars_to_convert}\n'.format(num_vars_to_convert=num_vars_to_convert)
    stats   += '\tno. vars with undefined diag files:   {diagf_ndef}\n\n'.format(diagf_ndef=diagf_ndef)

    stats   += '\tno. vars with undefined diag files AND \n'
    stats   += '\tw/o CCCma Check:                      {ndiag_ncheck}\n\n'.format(ndiag_ncheck=ndiag_ncheck)

    stats   += '\tAttempted conversions:                {attpt_conv}\n'.format(attpt_conv=attpt_conv)
    stats   += '\ttable definition errors:              {tbl_def_err}\n'.format(tbl_def_err=tbl_def_err)
    stats   += '\toptional deck pblms:                  {optdeck_pbl}\n'.format(optdeck_pbl=optdeck_pbl)
    stats   += '\tnot found:                            {notfound}\n'.format(notfound=notfound) 
    stats   += '\tCMOR exceptions:                      {cmorfail}\n'.format(cmorfail=cmorfail)
    stats   += '\tpycmor exceptions:                    {pycmorfail}\n\n'.format(pycmorfail=pycmorfail)
    stats   += '\tvars converted w/o exceptions:        {no_excpt}\n'.format(no_excpt=no_excpt)

    # create useful pycmor log files
    # -- dictionaries
    for dct in [tbl_def_err_vars,optdeck_pbl_vars,cmorfail_vars,pycmorfail_vars]:
        # only output log if errors occurred for this category
        if not len(dct['vars']) == 0: 
            pycmorlog_f     = "{}.log".format(dct['log_name'])
            pycmorlog_json  = "{}.json".format(dct['log_name'])
            pycmorlog_f     = os.path.join(pycmorlogtab_dir,pycmorlog_f)
            pycmorlog_json  = os.path.join(pycmorlogtab_dir,pycmorlog_json)
            # dump to json file
            with open(pycmorlog_json,'w') as f:
                json.dump(dct, f, indent=2, sort_keys=True)
            # write txt file log in readable format
            with open(pycmorlog_f,'w') as f:
                for v, txt in dct['vars'].iteritems():
                    f.write("\n{}:\n".format(v))
                    f.write("\t{}".format("\n\t".join(txt.split("\n"))))
                    f.write("\n")

    # -- lists
    for lst,fl in ((notfound_vars,"not_found.log"),(ndiag_ncheck_vars,"nodiag_nocheck.log")):
        # only output log if errors occurred for this category
        if lst:
            pycmorlog_f = os.path.join(pycmorlogtab_dir,fl)
            with open(pycmorlog_f,'w') as f:
                for v in lst: f.write("{}\n".format(v))

    print("\nSee {} for pycmor specific log files.".format(pycmorlogtab_dir))
    if use_cmorvar_logfile:
        print('\nSee {} for CMOR specific log files'.format(cmorlogtab_dir))
        stats += summarize_CMOR_output(cmorlogtab_dir)

    pycmor_logfile.write(stats)
    pycmor_logfile.close()

    '''

    old code from James's branch, delete once confirm no longer needed (24jan.19)
    
    if use_cmorvar_logfile:
        for cmor_logfile in os.listdir(cmortab_logdir):
            cmor_logfile_apath = os.path.join(cmortab_logdir,cmor_logfile)
            os.system('chmod a-w ' + cmor_logfile_apath) # ensure logfiles are read-only
        print('Variable-specific logfiles with errors & warnings from the CMOR routines are in: {}'.format(cmortab_logdir))
            
        # Clint: code to parse the logfiles could go here
  
    # quick summary of info for amor.py
    if os.path.exists(amor.logfile):
        with open(amor.logfile, 'r') as f:
            w = f.read()
            l = w.split('\n')
            l = [s for s in l if 'Output file' in s]
            n_output = len(l) # number of output netcdf files produced
        lw = []
        lw += ['no. of variables attempted:     ' + str(num_vars_to_convert)]
        lw += ['no. of netcdf files produced:   ' + str(n_output) + ' (by amor.py)']
        #fmt = '%.1f'
        fmt = '%i'
        lw += ['    ' + str(fmt % float(100*n_output/num_vars_to_convert)) + '% of all variables attempted in CMOR table ' + cmor_table]
        lw += ['    ' + str(fmt % float(100*n_output/nrows)) + '% of variables with defined diag files in CMOR table ' + cmor_table]
        lw += ['defined diag files:             ' + str(nrows)]
        lw += ['undefined diag files:           ' + str(diagf_ndef)]
        lw += ['optional deck problems:         ' + str(optdeck_pbl)]
        lw += ['not found:                      ' + str(notfound)]
        lw = ['Summary of conversion attempts for CMOR table ' + cmor_table + ':'] + [' '*4 + s for s in lw]
        border = '*'*60
        lw = ['\n' + border] + lw + [border]
        amor.msg('\n'.join(lw))
    '''

def log_err(logtxt, cntr, var, dct, logf_obj, add_txt = None):
    """
        Store information about error that occurred by:
            1. writing the defined text to a file object
            2. increment a counter associated with this error type
            3. store text in dictionary so it can be presented in a organized format
                at a later time.

        Inputs:
            logtxt     (str)            : text to be stored in the dictionary
            cntr        (int)           : original counter value
            var         (str)           : variable name
            dct         (dict)          : dictionary storying the information
            logf_obj    (file object)   : object to write the text to
            add_txt     (str)           : (optional) additional text that should be added to 
                                            logtxt after it is written to log file object,
                                            but before it is stored in the dictionary.

        Outputs:
            dct         (dict)  : updated dictionary
            error_cntr  (int)   : updated counter value
    """
    # write to logfile object 
    logf_obj.write("{}\n".format(logtxt))
    
    # if add_txt provided, add to log_txt
    if add_txt:
        logtxt += add_txt

    # increment counter and store variable error text in dictionary
    cntr += 1
    dct['vars'][var] = logtxt
    return dct, cntr

def summarize_CMOR_output(logdir):
    """
        Given the log directory, this function parses the output files from CMOR and
        provides useful output to the user.

        Note: this function assumes that the logfiles are named as ${varname}_*

        Inputs:
            logdir  (str)   : directory containing the log files. Note, this function does
                              not do a recursive search, so the files must live in this directory.

        Outputs:
            summary (str)   : summary text about the log files.
    """
    logfiles = os.listdir(logdir)

    # count how many log files were produced, and determine the distribution of errors and warnings
    vars_wth_err = []
    vars_wth_wrn = []
    for logfile in logfiles:
        var = logfile.split('_')[0]    # extract variable name

        # check its log for warnings/errors
        logfile_apath = os.path.join(logdir,logfile)
        with open(logfile_apath) as f:
            lg_txt = f.read()
        if 'Error:' in lg_txt: vars_wth_err.append(var)
        if 'Warning:' in lg_txt: vars_wth_wrn.append(var)

    summary =  '\n-----------------------------------------\n'
    summary += 'CMOR output stats:\n'
    summary += '\tCMOR logs produced:             {}\n'.format(len(logfiles))
    summary += '\tNo. logs with CMOR warnings:    {}\n'.format(len(vars_wth_wrn))
    summary += '\tNo. logs with CMOR errors:      {}\n'.format(len(vars_wth_err))
    return summary

def access_file(fn, logfile=None):
    """ Tries to access file fn, and writes errors to logfile
    """
    print "trying to access {}".format(fn)
    subprocess.call(['access', fn, fn])

    if not os.path.exists(fn):
    # verify the output file was created
        if logfile: logfile.write("Failed to access: {}\n\n".format(fn))
        return 1
    else:
        return 0

def create_user_table(runid, vardat, user_f_template='cccma_user_input.json', outpath='output'):
    """
        Using the variable table, experiment table, and default cccma_user_input.json table
        create custom user table for this variable.

        Inputs:
            runid           (str)   : runid for the experiment that produced the data
            vardat          (dict)  : dictionary containing information for the specified variable (should come from variable table)
            user_f_template (str)   : default file used as template for the user table (information from exp and var tables will
                                        be used to modify some of these values)

        Outputs:
            user_f_output   (str)   : modified user json filename
            err_log         (str)   : log of errors that occur during the process

        To Do:
            - Add variable info to table
    """

    err_log = ""

    usertab_dir     = "user_tables"                                         # user table directory
    user_f_output   = "cccma_{runid}_{CMORname}_user_input.json".format(    # user table filename
                        runid=runid, CMORname=vardat['CMOR Name'])
    user_f_output   = os.path.join(usertab_dir,user_f_output)

    # create dir for user json files
    if not os.path.isdir(usertab_dir): os.makedirs(usertab_dir)

    # get template data
    with open(user_f_template, 'r') as f:
        user_tab = json.load(f)

    # replace with pertinent experiment info
    user_tab, setexp_err = set_exp_info(user_tab, runid)
    err_log += setexp_err

    # replace with pertinent variable info
    #******** ADD ***********#

    if isinstance(outpath, (str, unicode)):
        # Specify output dir where CMOR-ized netcdf files will be placed
        if len(outpath) > 0:
            if not os.path.exists(outpath): os.makedirs(outpath)
            user_tab['outpath'] = outpath

    # write new file
    with open(user_f_output, 'w') as f:
        json.dump(user_tab, f, indent=2, sort_keys=True) # indenting and sorting make the json file readable by humans
        print 'Wrote file: ' + user_f_output

    return user_f_output, err_log

def set_exp_info(user_tab, runid, exptable='cmip6_experiments/cmip6_experiment.txt'):
    """
        Take in an existing user table and replace values with information defined in experiment table

        Inputs:
            user_tab            (dict)  : dictionary containing the user table info to be modified
            runid               (str)   : runid for the experiment that produced the data
            exptable            (str)   : absolute file name of the table containing info for CCCma experiments

        Outputs:
            updated_user_tab    (dict)  : dictionary containing the updated user table
            err_log             (str)   : string that contains error logging

        To Do:
            - Add Branch Time info to table
    """

    # define static parent time units and calendar
    #   - used for branch time meta data
    prnt_time_units = 'days since 1850-01-01'
    calendar        = '365_day'

    # define trivial key pairs to be replaced in new user table
    #   keys    : user table keys to be replaced
    #   values  : experiment info to set in user table
    replace_dict = {
        'activity_id'   : 'Activity ID',
        'experiment_id' : 'Experiment ID',
        'source_id'     : 'Source ID',
        'run_variant'   : 'Variant Info',
        'comment'       : 'Comment',
                    }

    # define variant info tuple
    variant_indices = [ ('realization_index','r'),
                        ('initialization_index','i'),
                        ('physics_index','p'),
                        ('forcing_index','f') ]

    # init error log and updated user table
    err_log = ""
    updated_user_tab = user_tab.copy()

    #=========================
    # extract experiment info
    #=========================
    expdict = parse_exptable(exptable)
    try:
        runid_dat = expdict[runid]
    except KeyError as exc:
        err_log += "Runid {} not found in {}\n".format(runid,exptable)
        err_log += "\t Not setting experiment info\n\n"
        return updated_user_tab, err_log

    #============================
    # execute simple replacements
    #============================
    for user_key, exp_key in replace_dict.iteritems():
        updated_user_tab[user_key] = runid_dat[exp_key]

    #=====================================
    # perform "more involved" replacements
    #=====================================
    # realization, initialization, physics, forcing
    expvariant = runid_dat['Variant Label']
    for var_inf in variant_indices:
        ind = expvariant.split(var_inf[1])[1][0]
        updated_user_tab[var_inf[0]] = ind

    # parent experiment ID and variant lable
    parent_runid = runid_dat['Parent Run ID']
    if not parent_runid == 'none':
        try:
            parent_expID    = expdict[parent_runid]['Experiment ID']
            parent_varlbl   = expdict[parent_runid]['Variant Label']
            updated_user_tab['parent_experiment_id'] = parent_expID
            updated_user_tab['parent_variant_label'] = parent_varlbl
        except KeyError as exc:
            err_log += "Parent runid {} not found in {}\n".format(parent_runid,exptable)
            err_log += "Failed to set 'parent_experiment_id' and 'parent_variant_label' in user table\n\n"

    # set branch time information
    #   -- get experiment table info
    exptbl_brncht_prnt = runid_dat['Branch Time in Parent']
    exptbl_brncht_chld = runid_dat['Branch Time in Child']

    #   -- convert to floats
    tmp = conv_str2date(exptbl_brncht_prnt)
    flt_brncht_prnt = cftime.date2num(tmp,prnt_time_units,calendar)
    tmp = conv_str2date(exptbl_brncht_chld)
    flt_brncht_chld = cftime.date2num(tmp,prnt_time_units,calendar)

    #   -- set values in updated user table
    updated_user_tab['parent_time_units']       = prnt_time_units
    updated_user_tab['calendar']                = calendar
    updated_user_tab['branch_time_in_parent']   = flt_brncht_prnt
    updated_user_tab['branch_time_in_child']    = flt_brncht_chld

    #===========================
    # add CCCma specific fields
    #===========================
    # runid and parent runid
    updated_user_tab['CCCma_runid']         = runid
    updated_user_tab['CCCma_parent_runid']  = parent_runid

    return updated_user_tab, err_log

def parse_exptable(exptable):
    """
        parse the pipe delimited experiment table turning it into a nested dictionary
        where the first key represents the runid.

        Inputs:
            exptable    (str)   : absolute location of the pipe delimieted experiment table

        Ouputs:
            expdict     (dict)  : dictionary of the data contained in exptable
    """
    #--- get experiment table
    with open(exptable,'r') as f:
        table = f.readlines()

    #--- parse out column names
    # skip first and last entries in split list, which are null entries
    cnames_tmp = table[0].strip().split('|')[1:-1]
    cnames = [ cname.strip() for cname in cnames_tmp ]

    #--- create experiment dictionary
    expdict = {}
    for row in table[1:]:
        runid_dict      = {}
        row_entries_tmp = row.strip().split('|')[1:-1]
        row_entries     = [ entry.strip() for entry in row_entries_tmp ]

        # if row in empty, skip
        if not row_entries: continue

        # loop over row entries and create dictionary for desired runid
        for key,entry in zip(cnames,row_entries):
            # skip runid
            if key == 'Run ID':
                runid = entry
                continue
            runid_dict[key] = entry

        # insert into expdict
        expdict[runid] = runid_dict
    return expdict

def conv_str2date(date):
    """
        take in a string and convert to cftime datetime object. Accepts dates seperated by "-" or
        ":".

        Note:   - this was written because we want to use cftime, which is the time package used
                  by the maintainers of netCDF (Unidata), but, as of 2019-01-19, it doesn't have
                  a function to do this.

                - the cftime.datetime object has a value for 'dayofwk' and 'dayofyr', and through
                  our construction here, it populates them with default values of -1 and 1. It is
                  not clear what they do. Nevertheless, they don't seem to affect our date calcs.

        Inputs:
            date        (str)   : string to be converted

        Outputs:
            otp_date    (cftime datetime object)    : converted output date
    """

    # set default error string
    err_str = "Unsupported date format! {}".format(date)

    # enforce formatting requirements
    if "-" in date and ":" in date:
        raise ValueError(err_str)
    elif "-" in date:
        delim = "-"
    elif ":" in date:
        delim = ":"
    else:
        raise ValueError(err_str)
    splt_date = date.split(delim)

    if len(splt_date) < 3:
        err_str += "\n\t Expecting a date with year, month, and day"
        raise ValueError(err_str)
    if len(splt_date) > 4:
        err_str += "\n\t Too many fields given. conv_str2date only accepts values for years, months, days, and hours"
        raise ValueError(err_str)
    if len(splt_date) == 3:
        splt_date.append("00")
    for val,var in zip(splt_date,['year','month','day','hour']):
        assert not "." in val,"Expecting an integer for {}".format(var)

    # extract values and assert expectations
    yr = int(splt_date[0])
    mn = int(splt_date[1])
    dy = int(splt_date[2])
    hr = int(splt_date[3])
    assert yr > 0,"Years must be positive"
    assert 1 <= mn <= 12,"Months must be within 1-12"
    assert 1 <= dy <= 31,"Days must be within 1-31"
    assert 0 <= hr <= 23,"Hr must be within 0-23"

    # FINALLY construct cftime datetime object
    otp_date = cftime.datetime(yr,mn,dy,hr)
    return otp_date
