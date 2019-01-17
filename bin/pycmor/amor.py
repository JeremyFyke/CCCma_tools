'''
Module to read AGCM output time series files (in CCCma binary format) and use CMOR python API to convert these to CF-compliant netcdf.

JA, Jan 2019
'''
###############################################################################
import os
import sys
machine = os.uname()[1]
import cmor
import json
import numpy as np
import time
import inspect
import pprint as pp
import model_time as mt
import datetime

reload(mt)  # testing

np.core.set_printoptions(linewidth=250)
np.core.set_printoptions(edgeitems=2)


###############################################################################
define_outpath = not True
# Should not redefine output path unless it can be done consistently for all of model (atmos + ocean)  (3jan.19)
# But if that's done, should be able to turn this option on here.
assert not define_outpath

if define_outpath:
    # Set path for output to appear. CMOR default is that this is in the current dir.
    # That's fine, but allow option to change it if desired. 
    if         machine in ['lxlp14.cccma.ec.gc.ca']:
        outpath='/HOME/rja/data/cmor_test/output/'
    elif    machine in ['eccc1-ppp1', 'eccc1-ppp2']:
        outpath='.'
    else:
        assert False, machine
###############################################################################
if True:
    # make sure no tab characters in this module (they can sneak in when I cut-paste code from other places)
    frame = inspect.currentframe()
    filepath = inspect.getfile(frame)
    with open(filepath, 'r') as f:
        w = f.read()
    assert '\t' not in w, 'tabs found in file ' + filepath
###############################################################################
# Load module that reads CCCma binary format.
lib_dir = None
if         machine in ['lxlp14.cccma.ec.gc.ca']:
    lib_dir = '/usr/local/cview2015/lib/x86_64'

    # version I compiled using Bill's source code (19dec.18)
    #lib_dir = '/HOME/rja/code/cview/from_Bill_Bird_19Dec2018/cccbin_py_test1'
    '''
    to switch the version, first edit sys.path to remove the previous lib_dir, e.g. sys.path = sys.path[:-1]
    then re-run the script with the new lib_dir specified
    the reload(cccma_py), below, is necessary, otherwise the previous version will be used
    but as long as reload is used, and the lib_dir has changed, the new module version is loaded
    '''
elif    machine in ['eccc1-ppp1', 'eccc1-ppp2']:
    #lib_dir = './cview2015/lib/x86_64'
    lib_dir = '/space/hall2/sitestore/eccc/crd/ccrn/users/rja001/CMIP6_work/cview2015/lib/x86_64'
    '''
    To make the cccma_py module available on ppp, I simply copied the binary on my laptop to ppp:
        acrnrja@lxlp14:/usr/local/cview2015/lib/x86_64$ rsync -tpu cccma_py.so rja001@sci-eccc-in.science.gc.ca:/space/hall2/sitestore/eccc/crd/ccrn/users/rja001/CMIP6_work/cview2015/lib/x86_64
    It seemed to work but perhaps we should compile this on ppp? I don't know where the source code is for cccma_py. 
    '''
assert lib_dir is not None, 'Need to specify location of cccma_py module for machine=' + machine

if lib_dir not in sys.path: 
    sys.path += [lib_dir]
    0
if not True:
    print 'sys.path:'
    for s in sys.path: print ' '*4 + s
    print
    print 'sys.path components containing "cview":'
    l = [s for s in sys.path if 'cview' in s]
    for s in l: print ' '*4 + s
    print

import cccma_py
print 'Using cccma_py version: ' + cccma_py.__file__
###############################################################################
def chksme(x):
    '''
    Return unique entries of input list (i.e. filter out any duplicates).
    '''
    return [x[m] for m in filter(lambda m: x[m] not in x[:m], range(len(x)))]

def getsme(x):
    '''
    Returns only the list entries that are repeated. 
    '''
    y = [x[m] for m in filter(lambda m: x[m] in x[:m], range(len(x)))]
    return y

def make_fake_grid(n, amin, amax):
    assert amax > amin
    assert n > 0
    da = (amax - amin)/(n + 1)
    d1 = np.linspace(amin, amax,n+1)
    d2 = d1[:-1]
    d3 = d1[1:]
    a = (d2 + d3)/2.
    d2.shape = (n,1)
    d3.shape = (n,1)
    b = np.concatenate((d2,d3),1)
    #print a
    #print b
    return a,b

def get_bounds(a, amin=None, amax=None):
    '''
    For some 1d array of grid values (e.g. latitude) find bounds. 
    '''
    assert len(a.shape) == 1
    if len(a) == 1:
        d1 = .05
        d2 = a[0]*np.array([ 1-d1, 1+d1 ])
        amin = d2.min()
        amax = d2.max()
    
    d1 = np.diff(a)
    assert all(d1 > 0) or all(d1 < 0)    # ensure monotonicity
    flip = all(d1 < 0)
    if flip: a = a[::-1]
    assert all(np.diff(a) > 0)
    
    n = len(a)
    # Get values at midpoints between the grid values
    d1 = (a[:-1] + a[1:])/2.
    # If amin,amax not given, make a reasonable assumption about what they should be
    if amin is None: amin = a.min() - np.diff(a).mean()/2.
    if amax is None: amax = a.max() + np.diff(a).mean()/2.
    # Ensure valid amin, amax values
    assert all(a > amin)
    assert all(a < amax)
    # Create array giving the bounds
    b = np.concatenate((np.array([amin]), d1), 0)
    b = np.concatenate((b, np.array([amax])), 0)
    
    if not True:
        print b
        print b.shape
        print a
        print a.shape
    
    # Rearrange the bounds array into the shape desired by CMOR, which is an n x 2 array (n = number of gridpoints). 
    d2 = b[:-1]
    d3 = b[1:]
    a = (d2 + d3)/2.
    d2.shape = (n,1)
    d3.shape = (n,1)
    b = np.concatenate((d2,d3),1)
    
    if flip: 
        #b = b[::-1,::-1]    
        # not sure if 2nd dim should be flipped... leave it for now (17dec.18)
        # (I don't know if CMOR allows grids that are decreasing)
        b = b[::-1,:]
    
    return b


def decode_cccma_level(y, scheme=''):
    '''
    Given a level encoded in CCCma's AGCM levels format (an IBUF(4) value), decode it to a pressure value (or if it's a model level, a 1000*eta value).
    '''
    if         scheme in ['default', '']:
        # The standard level encoding scheme, in which pressures between 100 and 10 hPa are represented with lower precision than other levels.
        if y < 0:
            x = -y/1e3
            d1 = x % 1
            d2 = x - d1
            x = d1*10**(1 - d2)
        else:
            x = float(y)
    else:
        assert False, scheme
    return x

def file_size_str(filepath):
    '''
    Return a string showing size of a file in a human-readable way (like the -h option for ls).
    Input: 
        a = file size, units = B (bytes)
    Note that if
        b = os.stat(filepath) 
    or
        b = os.path.getsize(filepath)
    then b.st_size is the file size in B.
    '''
    try:
        a = os.path.getsize(filepath)
    except:
        return ''
    m = 1024.
    d_b = {
        'B' : 1.
    ,   'KB': 1 / m
    ,   'MB': 1 / m**2
    ,   'GB': 1 / m**3
    ,   'TB': 1 / m**4
    ,   'PB': 1 / m**5
    }
    # list of units, in order of descending size of the unit
    uo = sorted([(d_b[s], s) for s in d_b])
    # choose the most sensible size to display
    for tu in uo:
        if (a*tu[0]) > 1: break
    su = tu[1]
    a *= tu[0]
    sa = str('%.3g' % a)
    return sa + ' ' + su

d_table = {}
def get_table_info(cmortable):
    '''  
    Get info from CMIP6 json tables.    
    Input:
        cmortable (str)     Name of the CMOR table ('CMIP6_Amon', 'CMIP6_coordinate', etc)
    '''

    path_cmortables = 'cmip6-cmor-tables/Tables'
    # this relies on the link in the working dir created by config-pycmor, e.g. 
    #     cmip6-cmor-tables -> /home/rja001/netcdf_conversion/ncconv/cmor_tools/cmip6-cmor-tables/

    ext = '.json'

    # If .json extension is part of cmortable, remove it
    if cmortable.endswith(ext): cmortable = os.path.splitext(cmortable)[0]

    # Get json file contents as a python dict
    tablepath = os.path.join(path_cmortables, cmortable + ext)
    with open(tablepath, 'r') as f:
        d = json.load(f)
        print 'Loaded contents of table: ' + cmortable
    #assert cmortable not in d_table
    d_table.update({cmortable : d})

def logfile(w, excep=False):
    write_logfile = True
    assert isinstance(w, (str, unicode))
    if write_logfile: 
        logfile = 'amor.log'
        logfile_dir = 'logfiles'
        if not os.path.isdir(logfile_dir): os.makedirs(logfile_dir)
        logfile_path = os.path.join(logfile_dir, logfile)
        if excep: w += '\nAborting'
        with open(logfile_path, 'a') as f:
            f.write(w + '\n')
    if excep:
        # replace this later with proper exception handling (10jan.19)
        assert False, w

        
def agcm_to_cmor(
        cmortable       = None
    ,   cmorvar         = None

    ,   cccunits        = None
    ,   cccts           = None
    ,   cccvar          = None

    ,   positive        = 'down'
    ,   dimensions      = None

    ,   user_f          = 'cccma_user_input.json'
    ,   ccchistory      = None
    ,   ccccomment      = None

    ,   strictfail_in   = False
    ,   cmor_logfile    = None
    ):
    '''
    Convert AGCM data in CCCma binary format to CMOR-ized netcdf.
    '''

    print '\n * starting agcm_to_cmor *\n'
    
    show_elapsed_time = True
    if show_elapsed_time:
        time_start = time.time()

    logfile('\n' + datetime.datetime.now().strftime('%d %b %Y, %H:%M:%S') + ', processing ' + cmorvar + '_' + cmortable)

    if not True: 
        # show input args & their values
        # (https://stackoverflow.com/questions/582056/getting-list-of-parameter-names-inside-python-function)
        frame = inspect.currentframe()
        args, _, _, values = inspect.getargvalues(frame)
        print 'function name "%s"' % inspect.getframeinfo(frame)[2]
        for i in args:
            print "    %s = %s (%s)" % (i, values[i], values[i].__class__.__name__)
        print


    dirpath = '.'
    filename = cccts

    filepath = os.path.join(dirpath, filename)

    ###########################################################################
    # copied from /usr/local/cview2015/cccma/filereader.py:

    #09/20/2010 - This variable controls whether superlabels should always override the regular field name.
    #          It is passed on to the binary file reader when the file is opened.
    #          When disabled, the original heuristics (from the 2008 IDL ccidv) are used.
    #          This MUST be left disabled in the CCCma_FileReader case for backward compatibility.
    #          If there's a need to enable it, create a subclass (see CCCma_FileReaderSuperlabels below)
    always_use_superlabels = False
    
    #10/30/2012 - The sort_vars property governs whether the set of records is sorted before
    #             being exposed to the python interface. With this enabled, the set of
    #             records with the same variable name is conglomerated and sorted by level and
    #             timestep. This is generally desirable behavior, but we provide the option
    #             to turn it off if the authors of individual files use the record order to
    #             store out of band information.
    sort_vars = True
    ###########################################################################

    # Open ccc file ("ccc" = CCCma binary format)
    f = cccma_py.open(filepath, always_use_superlabels, sort_vars)
    if f is None: logfile('Failed to open ccc time series file: ' + filepath, excep=True)
    s_size = '  (' + file_size_str(filepath) + ')'
    w = 'Opened file: ' + filepath + s_size
    logfile(w)

    lv = f.getvarlist()
    
    ###########################################################################
    show_file_info = True
    if show_file_info:
        # Display info to user about the variables found in the ccc file
    
        l_varname_keep = []
        if         filename in ['dc_cfmip_ws_02_1980_m10_gp.012'] and machine in ['lxlp14.cccma.ec.gc.ca']:
            # 21dec.18 testing Jason's ccc file
            l_varname_keep = ['CLCP', 'ICTP']
        
        nv_max = 5
        nv_tot = len(lv)
        nv = 1
        for v in lv:
            if len(l_varname_keep) > 0:
                if v.varname not in l_varname_keep: 
                    continue
            print
            for att in ['varname', 'var_index', 'timesteps', 'levels']:
                if not hasattr(v, att): continue
                a = getattr(v, att)
                if att in ['timesteps', 'levels']:
                    n = len(a)
                    m_max = 10
                    s = ''
                    if len(a) > m_max:
                        a = a[:m_max]
                        s = ', ...'
                    print att + ': ' + ', '.join([str(c) for c in a]) + s
                    print 'no. of ' + att + ': ' + str(n)
                else:
                    print att + ':', a
            ibuf = v.load_ibuf(0,0)    # seems only to work for input args 0,0, but that's fine I guess (do we ever need info from other IBUF's?)
            print 'IBUF: ', ibuf
            #print 'no. of times:  ' + str(len(v.timesteps))
            #print 'no. of levels: ' + str(len(v.levels))
            print 'data (timestep, level, array shape, min, max):'
            n = 0
            n_tot = len(v.timesteps)*len(v.levels)
            n_max = 15
            for k, t in enumerate(v.timesteps):
                for m, lev in enumerate(v.levels):
                    a = v.load_field(k,m) 
                    # If the field doesn't exist for this k,m then this function returns None.
                    # If it does exist then 'a' should be a numpy array containing the field at this timestep and level.
                    # The dimensions of the array seem to be lat x lon.
                    # The cccma_py.get_lats(n) function returns a numpy array giving the Gaussian grid latitudes for a given even number n.
                    # IBUF specifies the number of latitudes. 
                    # For longitude, there's a function in cccma/filereader.py but I haven't looked at it yet (13dec.18).
                    print ' '*4, t, lev, a.shape, a.min(), a.max()
                    #if m > 5:
                    #    print ' '*4, 'total ' + str(len(v.levels)) + ' levels available'
                    #    break
                    n += 1
                    if n > n_max: break
                if n > n_max: break
                                        
                #if k > 5:
                #    print ' '*4, 'total ' + str(len(v.timesteps)) + ' times available'
                #    break
                    
            print 'total no. of horizontal fields available: ' + str(n_tot)
            
            nv += 1
            if nv > nv_max: break
        
        print
        print 'total no. of variables available: ' + str(nv_tot)
    ###########################################################################

    # Create a dict holding all the variables in the file.

    l_varname = [v.varname for v in lv]
    assert chksme(l_varname) == l_varname    # require that variable name uniquely identifies each variable
    d_var = {}

    # Get info from the "dataset" json file (it will be used below to define the time grid, which depends on the calendar type)
    with open(user_f, 'r') as f:
        d_user_f = json.load(f)

    calendar = str(d_user_f['calendar'])

    td_units = 'days'

    # Reference date will be set according to experiment. 
    # The user_f file should have the required info.
    # For now (8jan.18) just assume 1 Jan 1850 as the reference date.
    #
    
    #d_ref = {'year' : 5200, 'month' : 1, 'day' : 1} # testing
    #d_ref = {'year' :    0, 'month' : 1, 'day' : 1} # ==> date as given in the ccc file will be used
    #d_ref = {'year' : 5203, 'month' : 1, 'day' : 1} # CMOR doesn't mind having negative values (tested this with year 5201 data)

    '''
    Following the 16 Jan 2019 data request meeting, we decided to use 1 Jan 1850 as the time origin for the monotonic time grid
    appearing in the netcdf files for all of our CMIP6 model output. (The monotonic time grid doesn't come from the ccc file, it 
    is defined here in this function.)
    
    This involves no relabelling of model time as it appears in the original model output files. It only affects the numerical
    value of the monotonic time grid. When CMOR is passed the correct units of the time grid, specified here by ref_date_str,
    it automatically converts the monotonic time grid values into a date range and uses that in the time string appearing in the
    netcdf file name. 
    
    In other words, if a CCCma diag time series file is labelled as year 5200, then CMOR-ized output file will also be labelled
    as 5200. 
    
    At some point we could decide to relabel model years, e.g. to indicate "year 0" of the piControl as being the first year that
    we submitted after allowing for spinup, not the first year of the model run. If so, this can be accomplished by relabelling
    the date stamps obtained from the ccc files. relabel_model_years=True does this. But we decided (16 Jan 2019) to NOT do this
    for our CMIP6 output since there's no need for it.
    '''
    d_ref = {'year' : 1850, 'month' : 1, 'day' : 1}    
    
    logfile('Using reference date:  {' + mt.date_print(d_ref, return_str=True) + '}')
    
    # Make string indicating the reference date, e.g. 'days since 1850-01-01 12:0:0.0'.
    # It's formatted in the same way as the cdtime module uses when it prints a date, since CMOR seems to understand this format.
    # (According to the CMOR manual, cdtime is what CMOR uses internally to convert between date and monotonic time.)
    #time_output = 'seconds'
    time_output = 'days'
    ref_date_str = time_output + ' since ' + str('%i-%i-%i %i:%i:%.1f' % tuple([d_ref[s] for s in mt.date_order]))

 
    relabel_model_years = not True
    if relabel_model_years:
        # model_year_offset = the model year that will be treated as year zero.
        # e.g. if the model ran 5000 years but we want to label year 4000 as year zero, set model_year_offset = 4000.
        model_year_offset = 5200

    #lv = lv[:3]    # testing
    
    # Loop over variables in the file
    for v in lv:
        # Initialize empty array
        a = v.load_field(0,0)
        nlat = a.shape[0]
        nlon = a.shape[1]
        nlev = len(v.levels)
        ntim = len(v.timesteps)
        shp = (nlat, nlon, nlev, ntim)    # store data as array with dimensions in the order: latitude, longitude, altitude, time
        a = np.zeros(shp)    # array of zeros
        a.fill(np.nan)        # fill it with NaN values
        # Loop over times & levels to fill the array
        for m in range(nlev):
            for k in range(ntim):
                b = v.load_field(k,m) 
                assert b.shape == (nlat, nlon)
                a[:,:,m,k] = b
        assert not any( np.isnan ( a.flatten() ) )    # ensure all the nan values were overwritten with data from the file
        dv = {
            'field'         : a
        ,   'ibuf'          : v.load_ibuf(0,0)
        ,   'latitude'      : cccma_py.get_lats(nlat)
        ,   'level'         : np.array( v.levels )
        ,   'time'          : np.array( v.timesteps )
        }
        assert isinstance( dv['latitude'], np.ndarray )
                
        if True:
            # Make assumption about longitude (17dec.18)
            dv['longitude'] = np.linspace(0, 360., nlon)
            
        if True:
            # Remove redundant longitude
            dv['field'] = dv['field'][:,:-1,:,:]
            dv['longitude'] = dv['longitude'][:-1]
            
        if True:
            # Assume that the levels are pressure levels with units of hPa
            # It won't be true for all fields - how to tell which ones? (ccc files have no metadata)
            dv['level_units'] = 'hPa'
            
        if True:
            # Assume any negative values in the 'level' array are CCCma level encoding for pressure levels above 10 hPa. 
            # The v.levels array from cccma_py seems to be in the wrong order for these levels, so reorder it here. 
            #
            # Ah, this seems to be due to sort_vars=True in cccma_py.open(). Setting it False puts the levels back in order.
            # However, setting it False also causes some variable names to be repeated in l_varname. 
            # Not sure why, and I can't see under the hood in cccma_py. 
            # So for now (17dec.18) I'll leave sort_vars=True and rearrange levels here as needed.
            
            #print dv['level']
            
            #ind = np.where(dv['level'] < 0)[0]
            #stop
            #if len(ind) > 0:
            if any(dv['level'] < 0):
                g1 = dv['level']
                nlev = len(g1)
                g2 = np.array( [ decode_cccma_level(m) for m in g1 ] )
                assert all(g2 == np.array( chksme(g2) ))    # levels must be unique
                lt = zip(g2,g1,range(nlev))
                lt = sorted(lt)
                ind = [t[2] for t in lt]
                assert ind == chksme(ind)    # ensure no repeated indices
                assert len(ind) == nlev
                a = dv['field']
                b = np.zeros(a.shape)
                b.fill(np.nan)
                g = np.zeros(nlev)
                for k,m in enumerate(ind):
                    #print k,m
                    b[:,:,k,:] = a[:,:,m,:]
                    g[k] = lt[k][0]
                assert not any( np.isnan ( a.flatten() ) )    # ensure all the nan values were overwritten with data from the file
                dv['field'] = a
                dv['level'] = g
                
            if True:
                # Convert units of time array.
                tv = dv['time']  # time grid as provided in the ccc file
                
                t = str(tv[0])
                if len(t) == 6:
                    time_input = 'YYYYMM'
                elif len(t) == 8:
                    time_input = 'YYYYMMDD'
                else:
                    assert False, time_input
                
                dpm = mt.get_dpm(calendar)
                
                check_date_parsing = True

                if time_input in ['YYYYMM']:
                    # Assume dv['time'] indicates the year & month, like so:
                    #   510101, 510102, 510103, 510104, ...
                    # indicating year 5101 month 01, year 5101 month 02, etc.
                    l = [str(m) for m in tv]
                    yr = np.array([int(s[:4]) for s in l])
                    mn = np.array([int(s[4:]) for s in l])
                    assert np.all(mn <= len(dpm))
                    if relabel_model_years: yr -= model_year_offset
                    lt = zip(yr,mn)

                    if check_date_parsing:
                        # Recreate the list of times to ensure that we've parsed the values correctly
                        lt2 = [(y + model_year_offset, m) for (y,m) in lt] if relabel_model_years else lt
                        l2 = [str('%.4i%.2i' % (y,m)) for (y,m) in lt2]
                        assert l == l2, 'Time values incorrectly parsed'

                    if True:

                        ld = [{'year': t[0], 'month': t[1], 'day': 1} for t in lt]
                        #print ld
                        # Compute total time (i.e. time elapsed since the reference date) for the dates in ld:
                        td = np.array([mt.date2time(d, d_ref, calendar, t_units=td_units) for d in ld])
                        
                        #print td
                        # td should now give the total time (in days) of the first day of each month since the reference date. 
                        
                        # Get days per month for each month in td
                        t_dpm = np.array([dpm[ d['month']-1 ] for d in ld])

                        # Remember the total time at first and last of each month
                        td_first = np.array(td)
                        #td_last  = td + t_dpm - 1
                        td_last = td + t_dpm  # oops, CMOR seems to want first day of the next month (it doesn't like gaps in the bounds)
                        # Create time bounds array from this
                        td_bnds = np.array( zip(td_first, td_last) )
                        
                        # Set td to indicate the midpoint day of each month (do we want this? 8jan.19)
                        td += t_dpm/2.
 
                    else:
                        # for testing, fix later (3jan.19)
                        
                        dpm = 30.
                        spd = 86400. # seconds per day
                        nt = len(tv)
                        td = np.arange(nt)*dpm 
                        td_first = np.array(td)
                        #td_last  = td + dpm - 1
                        td_last  = td + dpm
                        td_bnds = np.array( zip(td_first, td_last) )
                        
                        td += dpm/2. 
                        # add dpm/2 to 'td' so that time bounds indicate start/stop times of month
                        # this makes CMOR produce the correct time string in the file name
                        # it's a temporary fix until I properly handle time grids (7jan.19)
                        
                
                elif time_input in ['YYYYMMDD']:
                    # Assume dv['time'] indicates the year, month, and day, like so:
                    #   51010101, 51010102, ...
                    # indicating year 5101 month 01 day 01, year 5101 month 01 day 02, etc.
                    l = [str(m) for m in tv]
                    yr = np.array([int(s[:4]) for s in l])
                    mn = np.array([int(s[4:6]) for s in l])
                    dy = np.array([int(s[6:]) for s in l])
                    assert np.all(mn <= len(dpm)) # no month numbers larger than 12
                    assert np.all(dy <= 31) # no day numbers larger than 31
                    
                    if not True:
                        print l
                        print yr
                        print mn
                        print dy
                        
                    if relabel_model_years: yr -= model_year_offset

                    lt = zip(yr,mn,dy)
                    
                    if check_date_parsing:
                        # Recreate the list of times to ensure that we've parsed the values correctly
                        lt2 = [(y + model_year_offset, m) for (y,m) in lt] if relabel_model_years else lt
                        l2 = [str('%.4i%.2i%.2i' % (y,m,d)) for (y,m,d) in lt2]
                        assert l == l2, 'Time values incorrectly parsed'

                    
                    #print
                    #import cdtime
                    #cdtime.DefaultCalendar = cdtime.Calendar360
                    
                    t0 = time.time()
                    if not True:
                        ld = [{'year': t[0], 'month': t[1], 'day': t[2]} for t in lt[:1]]
                        #print ld
                        # Compute total time (i.e. time elapsed since the reference date) for the dates in ld:
                        td = np.array([mt.date2time(d, d_ref, calendar, t_units=td_units) for d in ld])
                        
                        print ld
                        print td
                    
                    elif not True:
                        ct_ref = cdtime.comptime( *tuple( [d_ref[s] for s in ['year', 'month', 'day']] ) )
                        td_ref = ct_ref.torel('day')
                        print ct_ref
                        print td_ref
                        
                    
                        ld = [ cdtime.comptime(*t) for t in lt ]
                        td = [ d.torel('day').value - td_ref.value for d in ld ] 
                        print ld
                        print td
                        
                    
                    else:
                        ld = [{'year': t[0], 'month': t[1], 'day': t[2]} for t in lt]
                        #print ld
                        # Compute total time (i.e. time elapsed since the reference date) for the dates in ld:
                        td = np.array([mt.date2time(d, d_ref, calendar, t_units=td_units) for d in ld])
                        
                        #print 'kasdlfjlasdfjldf'
                        #print td
                    
                    t1 = time.time()
                    print t1 - t0
                    
                    #print td
                    #print np.diff(td)
                    #print np.all(np.diff(td) == 1)

                    # td should now give the total time (in days) of the first day of each month since the reference date. 

                    # Remember the total time at first and last of each month
                    td_first = np.array(td)
                    td_last = td_first + 1
                    # Create time bounds array from this
                    td_bnds = np.array( zip(td_first, td_last) )
                    
                    '''
                    issues:
                    - I pass td as integer days to CMOR, but it changes these to halfway points. based on time_bnds I presume?
                      does cmor use cell_methods to tell it how to modify td based on time_bnds? 
                      is td even used, or just time_bnds? does it always require td?
                    - I've assumed here that YYYYMMDD time fmt indicates daily data. safe assumption for cccma data?
                      could add a check on the cmor_table name (is freq always uniquely associated w/ cmor_table? check the dreq)
                    '''
                    
                else:
                    assert False, time_input

                    
                if time_output in ['seconds']:
                    ts      = spd*td
                    ts_bnds = spd*td_bnds
                    dv['time'] = ts
                    dv['time_bnds'] = ts_bnds
                elif time_output in ['days']:
                    dv['time'] = td
                    dv['time_bnds'] = td_bnds

 
                
            
        varname = v.varname
        varname = varname.strip()    # remove any leading or trailing blank spaces
        
        dv['units'] = cccunits
        if not True:
            # Make assumption about units
            if         varname in ['U', 'V']:
                u = 'm s-1'
            else:
                u = ''
                #assert False, varname + ' units?'
            dv['units'] = u
        
        
        assert varname not in d_var
        d_var[varname] = dv
        
    
    # Dict d_var now holds all variables found in the file. Each key of dict d_var is a variable.
    if True:
        print '* '*50
        print 'Fields in ccc file:', d_var.keys()
        print
        for k in d_var.keys(): #[:1]:
            dv = d_var[k]
            '''
            Info stored for a given variable:
                dv.keys() = ['units', 'latitude', 'longitude', 'field', 'level', 'ibuf', 'time']
            '''
            print k
            for s in dv.keys():
                v = dv[s]
                if isinstance(v, np.ndarray):
                    w = s + ', array shape: ' + str(v.shape)
                elif isinstance(v, (str, unicode)):    
                    w = s + ': ' + v
                else:
                    w = s + ': ' + str(v)
                print ' '*4 + w
            print
        print '* '*50
    
    if not True:
        # debugging
        import pickle
        pf = open('debug.pkl', 'wb')
        pickle.dump(d_var, pf, pickle.HIGHEST_PROTOCOL)
        pf.close()
    

    # Convert variable to CMOR-ized netcdf using the CMOR python API.
    
    #d_varname_cmor2cccma = {
    #    'ua'            : 'U'
    #,    'va'            : 'V'
    #}
    
    # inverse of the above mapping
    #d_convert_varname_inv = {d_convert_varname[s] : s for s in d_convert_varname}
    #assert len(d_convert_varname) == len(d_convert_varname_inv) # ensure mapping is one-to-one
    
    #l_convert_cmor_var = ['ua', 'va']
    
    l_convert_cmor_var = [cmorvar]    
    
    cccvar = cccvar.upper() # table_utils.py converts this to lowercase, but for cccma_py output we need uppercase

    if True:
        # Some variables have a name in the ccc file that differs from that given in the time series file name (cccts)
        # The name used in the filename is the one that appears in the google spreadsheet's "CCCma TS var name" column.
        if True:
            # If the ccc file only contains one variable, assume that it's the correct one.
            if cccvar not in d_var:
                if len(d_var.keys()) == 1:
                    cccvar = d_var.keys()[0]        
        else:
            # Explicitly switch variable names for known mismatches.
            d_cccvar_switch = {
                # name used in filename     name appearing in ccc file
                'GZ'                        : 'PHI'
            ,   'T'                         : 'TEMP'
            ,   'W'                         : 'OMEG'
            ,   'CLWT'                      : 'ADD'
            ,   'FDL'                       : 'SUB'
            ,   'FSS'                       : 'SUB'
            ,   'FSSC'                      : 'SUB'
            ,   'Q'                         : 'SHUM'
            ,   'TCDCB'                     : 'CDCB'
            ,   'TCSCB'                     : 'CSCB'        
            }
            if cccvar in d_cccvar_switch:
                cccvar = d_cccvar_switch[cccvar]



    # Remove .json extension from cmortable, e.g. "CMIP_Amon.json" --> "CMIP_Amon" 
    if cmortable.endswith('.json'): cmortable = os.path.splitext(cmortable)[0] 
    
    for cmor_var in l_convert_cmor_var:

        '''
        need this? it's in nmor

        tables = []
        a = cmor.load_table("CMIP6_grids.json")
        tables.append(a)
        tables.append(cmor.load_table(cmortable))
        #print 'Tables ids:', tables
        
        '''
        

        #cccma_var = d_varname_cmor2cccma[cmor_var]
        #dv = d_var[cccma_var]
        if cccvar not in d_var:
            logfile('CCCma time series variable not found in ccc file: ' + cccvar + ' (variables in file: ' + ', '.join( sorted(d_var.keys()) ) + ')', excep=True)
        
        dv = d_var[cccvar]    # dv = dict containing the desired variable from the ccc file
        

        # CMOR tables location and setup
        #cmor.setup(inpath='Tables',netcdf_file_action=cmor.CMOR_REPLACE_4)
        #cmor.setup(inpath='cmip6-cmor-tables/Tables', netcdf_file_action=cmor.CMOR_REPLACE_4)
        #cmor.setup(inpath='cmip6-cmor-tables/Tables', netcdf_file_action=cmor.CMOR_REPLACE_4, logfile='whydidntitrythisearlier.log')
        d = {
            'inpath'                : 'cmip6-cmor-tables/Tables'
        ,   'netcdf_file_action'    : cmor.CMOR_REPLACE_4
        }
        if cmor_logfile and isinstance(cmor_logfile, (str, unicode)): d.update({'logfile' : cmor_logfile})
        cmor.setup(**d)
        
        
        
        

        # Define user json file
        #cmor.dataset_json("common_user_input.json")
        #cmor.dataset_json("cccma_user_input.json")
        cmor.dataset_json(user_f)


        
        #miptable='CMIP6_6hrPlev'
        #miptable='CMIP6_6hrLev'
        #miptable='CMIP6_Amon'
        #cmor.load_table(miptable + '.json')
        cmor.load_table(cmortable + '.json')
        

        # Get some info from the CMOR tables
        get_table_info(cmortable) # 
        get_table_info('CMIP6_coordinate')
        
        
        # Allow subsetting of times. This is just for testing.
        subset_times = None    # retain all times in the input file
        #subset_times = np.arange(5)    
        #subset_times = np.arange(2,17)        
        
        a = dv['field']


        # 'dims' identifies the order of dimensions of the data array 'a'.
        # This is the order of dims produced by loading the data using cccma_py (not the dims order required by CMOR).
        dims = ['latitude', 'longitude', 'level', 'time']
        d_axis_dims = {
            # 'axis' attribute from CMOR tables corresponding to the dimension names given in 'dims'
            'latitude'      : 'Y'
        ,   'longitude'     : 'X'
        ,   'level'         : 'Z'
        ,   'time'          : 'T'
        }
        '''
        How does CMOR know what are the dimensions of the data array?
        It seems to be from the order of axes in axis_ids. 
        So the list 'dims' needs to give the correct order of dimensions in the array 'a'.
        In the output CMORized netcdf file, the variable's history will contain a line like this:
            2018-12-17T23:45:06Z altered by CMOR: Reordered dimensions, original order: lat lon plev time. 
        The original order as given corresponds to 'dims', above. 
        If e.g. I rearrange dims to swap lat & lon, but do NOT actually change the order of dims in 'a', 
        (i.e. I make 'dims' and 'a' inconsistent) then the history in the netcdf output file will say:
            2018-12-17T23:46:42Z altered by CMOR: Reordered dimensions, original order: lon lat plev time.
        and CMOR will appear to have succeeded in writing the file (no error message or abort occurs), but 
        the output is incorrect.
        '''
        
        # Check that dimensions are as expected.
        assert dims == chksme(dims) # no repeated dimensions in the list
        assert len(dims) == len(a.shape) # ensures dims has the correct number of dimensions for the data array
        dims_req = dimensions.split()  # the dimensions requested (in the CMIP6 data request) for the variable
        assert dims_req == chksme(dims_req) # no repeated dimensions in the list
        if True:
            # Need to compare 'axes', rather than 'dimensions', because dimensions may have different names
            # in the data dict defined from the ccc file and the data request. 
            # Here an 'axis' is a spatial direction or time.
            axis_dims = [d_axis_dims[dn] for dn in dims]
            axis_dims_req = [str(d_table['CMIP6_coordinate']['axis_entry'][dn]['axis']) for dn in dims_req]
            if True:
                print 'ccc file:'
                print '    dimensions: ' + ', '.join(dims)
                print '          axes: ' + ', '.join(axis_dims)
                print 'requested:'
                print '    dimensions: ' + ', '.join(dims_req)
                print '          axes: ' + ', '.join(axis_dims_req)
            for ax in axis_dims_req:
                assert ax in axis_dims, 'Expected to find axis: ' + ax
            for ax in axis_dims:
                if ax not in axis_dims_req:
                    # If a dimension in dims isn't requested, it should have size 1.
                    dim = axis_dims.index(ax) # index of this dimension in the data array
                    #print dn, dim, dims, a.shape[dim]                
                    assert a.shape[dim] == 1, 'For axis ' + ax + ', unexpected size: ' + str(a.shape[dim])
        else:    
            for dn in dims_req:
                # Check that requested dimension is present in the data array
                assert dn in dims, 'Expected to find dimension ' + dn
        
            for dn in dims:
                if dn not in dims_req:
                    # If a dimension in dims isn't requested, it should have size 1.
                    dim = dims.index(dn) # index of this dimension in the data array
                    #print dn, dim, dims, a.shape[dim]                
                    assert a.shape[dim] == 1, 'For dimension ' + dn + ', unexpected size: ' + str(a.shape[dim])
        dim_time = dims.index('time')
        if subset_times is not None:
            a = np.take(a, subset_times, dim_time)
        
        if not True:
            # testing to see if I can mess up the dimensions
            dims = ['longitude', 'latitude', 'level', 'time']
            #dims = ['level', 'longitude', 'latitude', 'time']
            #dims = ['time', 'level', 'longitude', 'latitude']
            #a = a.transpose([1,0,2,3])    
        
        timeStr = None
        
        axis_ids = []        
        for dn in dims:
        #for dn in dims_req:
        # This loop needs to be over dims, not dims_req. 
        # Otherwise CMOR doesn't know about all the dimensions of the data array. 
        # The conversion can appear to work (CMOR completes with only warnings, not errors) but the output is wrong. 
        # This is what caused my problem with wonky output for tas_Amon (4jan.19).

            g = dv[dn]

            if        dn in ['latitude']:        
        
                #g = dv['latitude']
                b = get_bounds(g, -90, 90)
                d = {
                    'table_entry'       : 'latitude'
                ,   'units'             : 'degrees_north'
                ,   'coord_vals'        : g
                ,   'cell_bounds'       : b
                }
                axis_ids += [cmor.axis(**d)]
        
            elif    dn in ['longitude']:
        
                #g = dv['longitude']#[:64]
                b = get_bounds(g)
                d = {
                    'table_entry'       : 'longitude'
                ,   'units'             : 'degrees_east'
                ,   'coord_vals'        : g
                ,   'cell_bounds'       : b
                }
                axis_ids += [cmor.axis(**d)]
                
            elif    dn in ['level']:
                
                #level_set = 'plev19'
                #print d_table['CMIP6_coordinate']['axis_entry'][level_set]
                #print d_table[cmortable]['variable_entry'][cmorvar]
                
                # List of valid level sets
                l_level_set = []
                d = d_table['CMIP6_coordinate']['axis_entry']
                l_level_set += [str(s) for s in d if 'plev' in s]
                # Any other level sets to account for besides the 'plev' ones? 
                
                print 'Valid level sets: ' + ', '.join(l_level_set)
                
                level_set = None
                for s in dims_req:
                    if s in l_level_set: 
                        level_set = s
                        break
                        
                if level_set is None:
                    assert a.shape[2] == 1, 'Vertical dimension has size > 1 but level set not recognized'
            
                #g = dv['level']        
                if level_set in l_level_set:
                    # Extract a given set of levels
                    
                    #level_set = 'plev19'
                    #assert False  # where to get the levels info?
                    
                    logfile('Extracting level set: ' + level_set)
                    
                    d = d_table['CMIP6_coordinate']['axis_entry'][level_set]
                    gr = np.array( [float(s) for s in d['requested'] ])  # requested levels
                    g_conv = 1.
                    g_units = d['units'] # requested units
                    if g_units in ['Pa'] and dv['level_units'] in ['hPa']:
                        g_conv = 1e2
                    else:
                        assert False, d['units'] + ', ' + dv['level_units']
                    gr /= g_conv
                    ind = []
                    nr = len(gr)
                    for m in range(nr):
                        d1 = np.where( g == gr[m] )[0]
                        #print m, gr[m], d1
                        if         len(d1) == 1:    # level is found
                            ind += [ d1[0] ]
                        elif    len(d1) == 0:    # level is not found
                            continue
                        else:    # should not happen
                            assert False, str(d1)
                    assert len(ind) == nr, 'Not all requested levels were found'
                    # Create a new array of correct shape to hold the requested level set
                    shp = list(a.shape)
                    shp[2] = nr
                    b = np.ones(tuple(shp))
                    b.fill(np.nan)
                    for k,m in enumerate(ind):
                        b[:,:,k,:] = a[:,:,m,:]
                    assert not any( np.isnan ( b.flatten() ) )    # ensure all the nan values were overwritten with data from the file
                    a = b
                    gr *= g_conv # change units of requested levels back to their original ones
                    g = gr # replace levels grid from ccc file with the requested levels
                    del b, gr

                    d = {
                        'table_entry'   : level_set
                    ,   'units'         : g_units
                    ,   'coord_vals'    : g
                    }
                    axis_ids += [cmor.axis(**d)]
            
            elif    dn in ['time']:
        
                g = np.array(g, float)
                b = np.array( dv['time_bnds'], float )
                
                #b = get_bounds(g)  # was just for testing
                
                #print g
                #print b
                
                if True:
                    '''
                    determine the time string that CMOR will put in the filename
                    not required for anything except that I just want to see how CMOR gets it
                    it seems to assume a reference year of zero, consistent with metadata that ends up in the nc file:
                        time:units = "days since 0"
                    but how do I change that to indicate specified reference date? 
                    '''
                    t0 = b[0,0]
                    t1 = b[-1,-1]-1
                    
                    d_ref_cmor = {'year' : 0, 'month' : 1, 'day' : 1}
                    
                    ld = [mt.time2date(t, d_ref_cmor, calendar, t_units=td_units) for t in [t0, t1]]
                    #for d in ld: mt.date_print(d)
                    timeStr = '-'.join([str('%.4i' % d['year']) + str('%.2i' % d['month']) for d in ld])
                    #print 'Expect CMOR to put this time string in the filename: ' + timeStr

                if subset_times is not None:
                    g = np.take( g, subset_times, 0 )
                    b = np.take( b, subset_times, 0 )
                
                d = {
                    'table_entry'       : 'time'
                ,   'units'             : ref_date_str # e.g. 'days since 1-1-1 0:0:0'
                ,   'coord_vals'        : g
                ,   'cell_bounds'       : b
                }
                axis_ids += [cmor.axis(**d)]

                if ccccomment == "None": ccccomment = None # needed incase a null comment was cast to a string
                if ccchistory == "None": ccchistory = None
                misval = -1.e20 # Set the missing value to use for masked variable
                d = {
                    'original_name'     : cccvar
                ,   'history'           : ccchistory
                ,   'comment'           : ccccomment 
                ,   'missing_value'     : misval
                }
                if d_table[cmortable]['variable_entry'][cmor_var]['positive'] not in ['']: d.update({'positive' : positive})
                
                #for k,v in d_table[cmortable]['variable_entry'][cmor_var].iteritems(): print str('%-20s : %-20s' % (k, v))
                
                varid = cmor.variable(cmor_var, dv['units'], axis_ids, **d)

    
    
        if not True:
            '''
            How does CMOR know what are the dimensions of the data array?
            It seems to be from the order of axes in axis_ids.
            Below is some code to rearrange axes, but I think it's not needed since as long as 
            axis_ids is created in the same order as the actual order of dimensions in 'a' the results
            come out correctly. 
            
            So don't use this code, but leaving it here in case it turns out to be useful for anything (3jan.19).
            '''

            d_dim2axis = {
                # Identify the CMOR 'axis' names corresponding to these dimensions.
                # This is the 'axis' property found in the CMIP6_coordinate.json file. 
                'latitude'  : 'Y'
            ,   'longitude' : 'X'
            ,   'level'     : 'Z'
            ,   'time'      : 'T'
            }
            dimsa = [d_dim2axis[dn] for dn in dims]

            s = d_table[miptable]['variable_entry'][cmor_var]['dimensions']
            dims_r = s.split()    # the requested dimensions of the field
            dimsa_r = []
            for dn in dims_r: 
                d = d_table['CMIP6_coordinate']['axis_entry'][dn]
                dimsa_r += [ str(d['axis']) ]
                
            #dimsa_r = ['T', 'Z', 'Y', 'X']
                
            assert dimsa == chksme(dimsa)
            assert dimsa_r == chksme(dimsa_r)
            assert len(dimsa) == len(dimsa_r)
            perm = []
            for dn in dimsa_r:
                perm += [dimsa.index(dn)]
            
            print a.shape
            a = a.transpose(perm)
            print a.shape


        if define_outpath:
            current_dir = os.getcwd()
            os.chdir(outpath) 
            '''
            is there a better way to specify the output dir than changing dir here?
            
            yes, by setting the 'output' attribute in the dataset json file (the user_f input arg to this function)
            it can be a path relative to the current dir, or an absolute path
            the python API just passes things straight to cmor functions 
                see ~/.conda/envs/CMOR/lib/python2.7/site-packages/cmor/pywrapper.py
                it goes to the _cmor module
                the _cmor.py file is a frontend for the _cmor.so binary
            there doesn't seem to be a way to modify the info once it is ingested by cmor functions
            so to modify the output path here in this script, probably best to modify the user_f file prior to loading it using cmor.dataset_json()
            '''

        cmor.write(varid, a)
        outfile=cmor.close(varid, file_name=True)
        cmor.close()
        
        if define_outpath:
            os.chdir(current_dir)
            outfile = os.path.join(outpath, outfile)

        print 'Wrote file: ' + outfile
        logfile('Output file: ' + outfile)
        # note, cmor.get_final_filename() also can provide the final filename
        
              
    if timeStr:
        #print 'Expected CMOR to put this time string in the filename: ' + timeStr 
        s = 'and it did' if timeStr in outfile else 'but it didn\'t'
        logfile('Expected CMOR to put this time string in the filename: ' + timeStr + ' (' + s + ')')

    if show_elapsed_time:
        time_stop = time.time()
        t = time_stop - time_start
        print 'Time for conversion in amor.agcm_to_cmor(): ' + str('%.2f' % t) + ' s (' + str('%.2g' % float(t/60.)) + ' min)'
        
    print '\n * finished agcm_to_cmor *\n'



###############################################################################

