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
    return table

def convert_table(tab_dat, runid, cmor_table, datapath, chunk, cmorvars=None):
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
    logfile     = open('pycmor-driver-log_' + runid + '_' + cmor_table + '.log',"w")
    diagf_ndef  = 0
    notfound    = 0
    hardfail    = 0
    nrows       = 0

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

        # Control prints to stdout
        print '\n\n\n'
        print ' '
        print '****************************************************************'
        print ' '  
        print "Working on", var

        # Figure out which filename to look for and find it on disk
        #   - note: saved files in lowercase
        diagfile=row['CCCma diag file']
        if diagfile:
            diagfile = diagfile.replace(' ','').lower() 
        else:
            # update stats and skip
            logfile.write("Diag file not defined for {}\n\n".format(var))
            diagf_ndef  += 1
            nrows       -= 1
            continue

        # Get TS variable names from the variable table. There might be one 
        # or more, in which cas they should be processed by an optional deck.
        tsvars=row['CCCma TS var name'].split(' ')
        tsvars = list(filter(None, tsvars))        # remove empty strings.
        tsvars = [ v.lower() for v in tsvars ] # lower case needed.

        # Test if there is an optional deck, and apply it if it exists.
        pfx='sc_{runid}_{chunk}_{diagfile}'.format(runid=runid, 
                                                   diagfile=diagfile,
                                                   chunk=chunk)
        optdeck=row['CCCma optional deck'] # The CCCma deck
        inv=' '.join(tsvars)               # space separated input TS vars
        out='derived'                      # Output suffix

        if optdeck:
            print "Applying optional deck: {deck}".format(deck=optdeck)
            subprocess.call([optdeck, pfx, inv, out])
            file4cmor=pfx + '_' + out
            if not os.path.exists(file4cmor):
            # verify the output file was created
                logfile.write("Failed to produce output from optional deck: {}")
                continue 
        elif (not optdeck) and (len(tsvars) == 1):
            # No optional deck, and exactly 1 input variable
            file4cmor=pfx + '_' + inv            
        elif (not optdeck) and (len(tvars) == 1):
            # There should not be mulitple input variables without an optional deck
            logfile.write("Multiple variables: {}, but no optional deck\n".format(inv))
            continue


        # All ocean/NEMO related realms
        orealms=['ocean', 'seaIce', 'ocnBgchem', 'ocean seaIce',
                 'seaIce ocean']
        # All AGCM related realms
        arealms=['atmos', 'land', 'landIce', 'land landIce',
                 'landIce land']

        modeling_realm=row['modeling_realm']  # realm of the current variable


        # Call CMOR, either for AGCM or NEMO related variables
        if modeling_realm in orealms:
        # OCEAN VARS DONE HERE

            # If an optional deck was called above, we already have
            # the ouput file locally, and it is named in file4cmor.
            # Otherwise, we need to try and access the file now.
            if not optdeck:
                file4cmor=file4cmor + '.nc'
                result = access_file(file4cmor, logfile)
                if result == 1:
                    # The file was not accessed successfully.
                    print 'failed to access {}'.format(file4cmor)  
                    notfound+=1
                    continue
                    
            # find the NEMO mesh mask file
            # mc_rc2-hist-002_2014_m01_mesh_mask.nc 
            fn='mc_{runid}_*_mesh_mask.nc*'.format(runid=runid)
            fp=os.path.join(datapath, fn)     
            gridpath=glob.glob(fp)
            if gridpath:
                gridpath=gridpath[0] 
            else:
                logfile.write("Could not find NEMO mesh mask file: " + fp)

            try:
            # This try-except block will print any errors
            # but prevent the code from stopping due to an
            # error in one variable

                # create user table and get name of generated json file
                user_f, setusertab_err = create_user_table(runid, row) 
                logfile.write(setusertab_err)

                # call nemo_to_cmor with args from the variable table
                print "b4 nmor"
                print var
                nmor.nemo_to_cmor('CMIP6_' + cmor_table + '.json', 
                             str(var), 
                             str(row['CCCma units']),
                             file4cmor,
                             str(tsvars[0]),
                             gridpath,
                             positive='down',
                             user_f=user_f,
                             ccchistory=str(row['CCCma optional deck']),
                             ccccomment=str(row['CCCma comment'])
                            )

            except Exception as exc:
                print traceback.format_exc()
                print exc
                logfile.write("CMOR exception on " + var + "\n\n")
                hardfail+=1

        elif modeling_realm in arealms:
        # AGCM VARS DONE HERE

            # If an optional deck was called above, we already have
            # the ouput file locally, and it is named in file4cmor.
            # Otherwise, we need to try and access the file now.
            if not optdeck:
                result = access_file(file4cmor, logfile)
                if result == 1:
                    # The file was not accessed successfully.
                    print 'failed to access {}'.format(file4cmor)  
                    notfound+=1
                    continue

            # James to insert here...

            # amor.agcm_to_cmor(...)
            print "Passing on AGCM processing cmorizing, which is yet to be implemented."

        else:
            # Don't recognize the realm
            print "Realm {} not known by pycmor".format(modeling_realm)
            notfound+=1

    stats='\n-----------------------------------------\n'
    stats+='undefined diag files:           {diagf_ndef}\n\n'.format(diagf_ndef=diagf_ndef)
    stats+='nrows with defined diag files:  {nrows}\n'.format(nrows=nrows)
    stats+='not found:                      {notfound}\n'.format(notfound=notfound) 
    stats+='hard fails:                     {hardfail}\n'.format(hardfail=hardfail)
    logfile.write(stats)
    logfile.close()

def create_user_table(runid, vardat, user_f_template='cccma_user_input.json'):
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

    # define user name
    user_f_output = "cccma_{runid}_{CMORname}_user_input.json".format(
                        runid=runid, CMORname=vardat['CMOR Name'])

    # get template data
    with open(user_f_template, 'r') as f:
        user_tab = json.load(f)

    # replace with pertinent experiment info
    user_tab, setexp_err = set_exp_info(user_tab, runid)
    err_log += setexp_err

    # replace with pertinent variable info
    #******** ADD ***********# 

    # write new file
    with open(user_f_output, 'w') as f:
        json.dump(user_tab,f)

    return user_f_output, err_log

def set_exp_info(user_tab, runid, exptable='cmip6_experiment.txt'):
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

    # **** ADD BRANCH TIME INFO ***** #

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

def access_file(fn, logfile):
    """ Tries to access file fn, and writes errors to logfile
    """
    print "trying to access {}".format(fn)
    subprocess.call(['access', fn, fn])

    if not os.path.exists(fn):
    # verify the output file was created
        logfile.write("Failed to access: {}".format(file4cmor))
        return 1
    else:
        return 0

def create_user_table(runid, vardat, user_f_template='cccma_user_input.json'):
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

    # define user name
    user_f_output = "cccma_{runid}_{CMORname}_user_input.json".format(
                        runid=runid, CMORname=vardat['CMOR Name'])

    # get template data
    with open(user_f_template, 'r') as f:
        user_tab = json.load(f)

    # replace with pertinent experiment info
    user_tab, setexp_err = set_exp_info(user_tab, runid)
    err_log += setexp_err

    # replace with pertinent variable info
    #******** ADD ***********# 

    # write new file
    with open(user_f_output, 'w') as f:
        json.dump(user_tab,f)

    return user_f_output, err_log

def set_exp_info(user_tab, runid, exptable='cmip6_experiment.txt'):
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

    # **** ADD BRANCH TIME INFO ***** #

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
