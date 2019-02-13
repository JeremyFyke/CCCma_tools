"""
    This module contains code that will be used to test for compliance with ESGF standards.
    The functions here can be imported or it can be called from the command line.
"""
import table_utils as tu
import subprocess

class CMORtableError(Exception):
    """
        Error class that will be raised when inconsistencies are found between 
        CCCma CMOR tables and the true CMOR tables
    """
    pass

def verify_CMORtab(tab_dat, CMOR_table, cmip6_cmortab_dir='cmip6-cmor-tables/Tables', full_check=False):
    """
        Take in dictionary and compare to information in "true" CMIP CMOR tables, checking for 
        consistency and throwing an exception if not. By default, it just checks that the 
        variables in 'tab_dat' are contained in the true CMOR tables, but if full_check is 
        set to true, it checks that all fields for each variable found in the true tables
        are found and match those in tab_dat.
        
        Inputs: 
            tab_dat             (dict)  : dictionary containing data to be verified
            CMOR_table          (str)   : name of CMOR table to check (ex: Omon)
            cmip6_cmortab_dir   (str)   : directory containing the true CMOR tables
            full_check          (bool)  : set to true for comprehensive check of variable fields
    """
    
    # get true table values
    cmipCMOR_tab        = tu.get_vartab(cmip6_cmortab_dir,CMOR_table) 
    cmipCMOR_tab_dat    = cmipCMOR_tab['variable_entry']

    # loop through tab_dat and compare values against cmipCMOR_tab_dat
    for var,row in tab_dat.iteritems():
        assert var == row['CMOR Name']

        # get "true" variable data
        try:
            cmipCMOR_tab_var = cmipCMOR_tab_dat[var]
        except KeyError as e:
            raise CMORtableError("{} not found in CMIP6 CMOR table {}!".format(var,CMOR_table))

        # if desired check that all fields match
        if full_check:
            for key,cmipCMOR_val in cmipCMOR_tab_var.iteritems():
                try:
                    if not row[key] == cmipCMOR_val:
                        err_txt = "{}: CCCma attribute {} does not match the value in the CMIP6 {} table!".format(var,key,CMOR_table)
                        raise CMORtableError(err_txt)
                except KeyError as e:
                    err_txt = "{}: CMIP6 attribute {} not found in CCCma {} table!".format(var,key,CMOR_table) 
                    raise CMORtableError(err_txt)

def parse_PrePARE(output):
    """
        Take in output from PrePARE and parse it, returning the stats, i.e. how many files were scanned,
        or how many resulted in errors.
        
        Inputs:
            output  (str) : output from PrePARE

        Ouputs:
            stats   (dict)
    """
    # initiate dict object
    stats = {}

    # define stat line identifiers
    num_files_str   = 'Number of files scanned:'
    num_errs_str    = 'Number of file with error(s):'

    # define regex color code identifier
    rm_clrcds = re.compile(r'\x1b.*')
    
    # loop through output lines and grab stats from the stats lines
    for line in output:
        if num_files_str in line:
            num_files = line.split()[-1]
        elif num_errs_str in line:
            num_errs = line.split()[-1]

    # convert to integer values after removing color codes
    num_files   = int(rm_clrcds.sub("",num_files))
    num_errs    = int(rm_clrcds.sub("",num_errs))

    # store stats and return 
    stats['files_scanned']  = num_files
    stats['files_w_errs']   = num_errs
        

def parse_cfcheck(output):
    """
        Take in output from cfchecks and parse it, returning the stats.
    """

def test_compliance(fls, log_f, cmip6_cmor_tables_pth='cmip6-cmor-tables/Tables'):
    """
        Run the given list of files through the (at the moment, predicted) 'compliance pipeline',
        and confirm if it is publishable or not.

        Note that at the moment we parse the output to figure out what happened, but its possible there 
        is a better/cleaner way.. maybe via return codes?

        Inputs: 
            fls                     (str/list of str)   : list of files to check
            log_f                   (str)               : file to store the output
            cmip6_cmor_tables_pth   (str)               : location of the TRUE cmor tables
    """
    # define static strings
    file_seperator  = "\n***************************************************************************\n"
    PrePARE_head    = "PrePARE\n++++++++++\n"
    CFchecker_head  = "\n\nCFchecker\n++++++++++++++\n"
    stdout_head     = "......................\n        stdout        \n......................\n"
    stderr_head     = "......................\n        stderr        \n......................\n"

    # init lists
    PrePARE_errs = []
    cfcheck_errs = []
    cfcheck_wrns = []

    # check if a single file or list of files was given
    # and create single element list if so
    if isinstance(fls,str):
        fls = [fls]

    for fl in fls:
        # PrePARE
        cmd = ['PrePARE', '--table-path', cmip6_cmor_tables_pth, fl]
        pp_proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        (pp_stdout,pp_stderr)   = pp_proc.communicate()
        pp_rc                   = pp_proc.returncode

        # cf-checker
        cmd = ['cfchecks',fl]
        CFchck_proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        (CFchck_stdout,CFchck_stderr)   = CFchck_proc.communicate()
        CFchck_rc                       = CFchck_proc.returncode

        # write output to log_f
        with open(log_f,'w') as f:
            # write seperator 
            f.write(file_seperator)
            f.write(fl)
            f.write(file_seperator)

            # write PrePARE output
            f.write(PrePARE_head)
            f.write("Return code: {}\n".format(pp_rc))
            f.write(stdout_head)
            f.write(pp_stdout)
            f.write(stderr_head)
            f.write(pp_stderr)

            # write CF checker output
            f.write(CFchecker_head)
            f.write("Return code: {}\n".format(CFchck_rc))
            f.write(stdout_head)
            f.write(CFchck_stdout)
            f.write(stderr_head)
            f.write(CFchck_stderr)
            f.write("\n")

