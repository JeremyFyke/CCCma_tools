""" Module for defining CCCma NEMO grids, reading NEMO netCDF and handing
    over to CMOR for writing in CMIP6/CF compliant output.

    NCS, 12/2018

    TO DO:
      - Implement proper masking of NEMO data (for land points). Currently var=0.0 is masked.
      - Fix defintion of z-grid bounds
      - Figure out where to determine if positive=up or down
      - Implement addition "grid types", including "basin" and "oline" dimensions
   
"""
import cmor             
import xarray as xr
import numpy as np
import warnings
import traceback

def nemo_to_cmor(cmortable, cmorvar, units, cccts, cccvar, nemo_grid_file, 
                 positive='down', user_f='cccma_user_input.json', ccchistory=None, 
                 ccccomment=None, strictfail_in = False, cmor_logfile=None):
    """Read a CCCma timeseries, define grids, and pass to CMOR

       Inputs:
          cmortable  (str)    : The CMOR table being used (e.g. 'CMIP6_Omon.json')
          cmorvar    (str)    : The CMOR variable name (e.g. 'thetao')
          units      (str)    : Units of the data provided in cccts/cccvar (e.g. 'K').
          cccts      (str)    : filename (or fullpath) of the nemo netcdf timeseries.
          cccvar     (str)    : The CCCma variable name, as found in the cccts file.
          nemo_grid  (str)    : Specifies the grid ("mesh_mask") file to use
          positive   (str)    : 'up' or 'down' for fluxes
          user_f     (str)    : filename (or fullpath) of the user json file to be used by cmor
          ccchistory (str)    : Operations on original vars to get the cccvar
          ccccomment (str)    : Additional comments
          strictfail (bool)   : Any warnings lead to an exception

      Outputs:
          CMOR output is written to stdout/stderr
          If successfull, the CMORized file will appear in the CMIP6 directory.
    """
    global strictfail
    strictfail = strictfail_in
    misval = -1.e20 # Set the missing value to use for masked variable
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Load & setup CMOR tables
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
  
    # CMOR tables location and setup
    d = {
        'inpath'                : 'cmip6-cmor-tables/Tables'
    ,   'netcdf_file_action'    : cmor.CMOR_REPLACE_4
    }
    # if log file defined and has a unicode string name set into cmor
    if cmor_logfile:
        if isinstance(cmor_logfile, (str, unicode)): 
            d.update({'logfile' : cmor_logfile})
        else:
            print("cmor log filename must be a unicoded string...")
            print("\tsending cmor output to stdout")
    cmor.setup(**d)

    # Define user json file
    cmor.dataset_json(user_f)

    tables = []
    a = cmor.load_table("CMIP6_grids.json")
    tables.append(a)
    tables.append(cmor.load_table(cmortable))
    #print 'Tables ids:', tables

    cmor.set_table(tables[0])

    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Open NEMO file and parse grid dimensions
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Load the NEMO grid definition file
    try:
        nemo_grid = xr.open_dataset(nemo_grid_file)
    except Exception as exc:
        print traceback.format_exc()
        print exc
        raise ValueError("Could not open NEMO mesh_mask file: {}".format(nemo_grid_file))

    # Load the grid dimension data from NEMO time-series (cccts file) using xarray
    # Actual data and times will be read later
    #   - Before progressing make sure there isn't a cached dr lying around.
    #     Instead of doing this, we could instead do some explicit garbage 
    #     collecting when a cmor exception is thrown, but this will work for now
    dr = xr.open_dataset(cccts, decode_times=False)
    if not cccvar in dr.variables: 
        dr.close()
        dr = xr.open_dataset(cccts, decode_times=False)

    # One way to figure out the dimensionality
    ndim=len(dr.coords)

    # Determine whether the variable has a vertical dimension by searching to see if a coordinate
    # with 'depth' in the name exists
    has_z = False
    depth_var = None
    # Loop through coordinates and 
    for coord in dr.coords:
        if 'depth' in coord:
            has_z = True
            depth_var = coord
            break

    # Check for existence of x and y
    has_x = 'x' in dr.dims
    if has_x: # Need to additionally check that the coordinate is more than 1 entry
        if dr.dims['x'] < 2:
            has_x = False
    has_y = 'y' in dr.dims
    if has_y: # Need to additionally check that the coordinate is more than 1 entry
        if dr.dims['y'] < 2:
            has_y = False

    # Determine what type of variable this is (2d, 3d, x-section, y-section, timeseries)
    field_type = None
    if   has_x and has_y and not has_z:
        field_type = '2d'
    elif has_x and has_y and has_z:
        field_type = '3d'
    elif has_y and has_z:
        field_type = 'y-section'
    elif has_x and has_z:
        field_type = 'x-section'
    elif not has_x and not has_y and not has_z:
        field_type = 'timeseries'
    else:
        raise_error("Unknown field type")

    # Determine which grid this variable lives on
    hor_stagger = None
    ver_stagger = None
    if field_type != 'timeseries':
        if has_z :
            hor_stagger = deduce_horizontal_stagger(dr, cccts, has_z)
            ver_stagger = deduce_vertical_stagger(dr, cccts)
        else:
            hor_stagger = deduce_horizontal_stagger(dr, cccts, has_z)        

    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Define grid & variable using CMOR table properties
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # TODO:
    # - mask with appropriate mask
    # - parse according to dims in file (partly done)
    # - Set proper depth bounds (currently fake)

    # horizontal axes
    # For the NEMO tripolar grid we need to define the index axes first, and 
    # then define the actual grid with 2D lon/lat using cmor.grid.
 
    if has_x:
        lon_coords = dr.nav_lon.values
        x = dr.x.values
        ilon = cmor.axis(table_entry= 'i_index',
                         units= '1', coord_vals=x)
    if has_y:
        lat_coords = dr.nav_lat.values
        y = dr.y.values
        ilat = cmor.axis(table_entry= 'j_index',
                         units='1', coord_vals=y)
    if has_x and has_y:
        # Data contains x & y dimensions and grid needs to be defined
        grid_id = cmor.grid([ilat, ilon], lat_coords, lon_coords)

    # Time axis
    cmor.set_table(tables[1]) # the actual CMOR table being used, e.g. Omon
    itime = cmor.axis(table_entry='time',
                      units=dr.time_counter.units)

    if has_z:
        # Note here that the bottom level of all files is identically 0.
        depth_coords = dr[depth_var].values[:-1] # depths
        # For a t-grid, the cell bounds are top and bottom interface (w-points)
        if   ver_stagger == 'w':
           cell_bounds = np.append(0.,nemo_grid['gdept_0'][0,1:])
        elif ver_stagger == 't':
           cell_bounds = np.append(0.,nemo_grid['gdepw_0'][0,1:])

        idep = cmor.axis(table_entry='depth_coord',
                         units='m', coord_vals=depth_coords,
                         cell_bounds=cell_bounds)

    if   field_type == '3d':
        axes=[itime, idep, grid_id]
    elif field_type == '2d': 
        axes=[itime, grid_id]
    elif field_type == 'timeseries':
        axes=[itime]

    if ccccomment == "None": ccccomment = None                      # needed incase a null comment was cast to a string
    if ccchistory == "None": ccchistory = None
    varid = cmor.variable(cmorvar, units, axes, positive=positive,
                          original_name=cccvar, history=ccchistory, 
                          comment=ccccomment, missing_value=misval)
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Do the CMOR writing
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    for i in range(12): #len(dr.time_counter.values)):
        vardat = dr[cccvar][i,...].values
        vardat = apply_mask(vardat, hor_stagger, ver_stagger, nemo_grid, field_type)
        if has_z: # Remove the bottom layer
            vardat = vardat[:-1,...]
        blist=[(dr.time_counter_bnds.values[i][0],dr.time_counter_bnds.values[i][1])]
        cmor.write(varid, vardat, 1, time_vals=dr.time_counter.values[i],
                   time_bnds=blist)

    # close CMOR and dataset
    dr.close()                  # explicit close is req'd to avoid caching issues
    cmor.close()

def deduce_horizontal_stagger(cmorvar, filename, has_z):
    """Determine where on the horizontal grid the variable exists

       For a 2d variable, at CCCma all variables in a file exist on the same grid for the ocean
       model. For a 3d variable a second consistency check is done by ensuring that the last letter
       of the 'depth' variable denotes the same grid.
    """
    coords = cmorvar.coords
    stagger = dict.fromkeys( ['filename','depthname','longname'], None )
    ## First see if we can deduce the grid from the filename
    # Define the filenames corresponding to the t, u, and v points
    t_grid_names = ['grid_t', 'grid_w', 'ptrc_t', 'diad_t']
    u_grid_names = ['grid_u']
    v_grid_names = ['grid_v']
    f_grid_names = ['grid_f']
    # Check to see if the filename matches any of the known grid conventions
    for file_id in t_grid_names:
        if file_id in filename:
            stagger['filename'] = 't'
            break
    for file_id in u_grid_names:
        if file_id in filename:
            stagger['filename'] = 'u'
            break
    for file_id in v_grid_names:
        if file_id in filename:
            stagger['filename'] = 'v'
            break
    for file_id in f_grid_names:
        if file_id in filename:
            stagger['filename'] = 'f'
            break
    ## If a 3d variable, try to determine stagger from the name of the depth variable
    depth_names = ['deptht','depthu','depthv','depthw']
    if has_z:
        for depth_name in depth_names:
            if depth_name in coords:
                stagger['depthname'] = depth_name[-1]
                # depthw seems like it always corresponds to the horizontal t-point
                if stagger['depthname'] == 'w':
                    stagger['depthname'] = 't'
                break

    ## Lastly check to see if we can figure out the stagger from the long name of the variable
    longnames = [ cmorvar[var].attrs['long_name'].lower() for var in cmorvar.variables 
                                                          if 'long_name' in cmorvar[var].attrs ]
    u_keywords = ['eastward',  'i-axis', 'u point']
    v_keywords = ['northward', 'j-axis', 'v point']
    for longname in longnames:
        if any( [ key in longname for key in u_keywords ] ):
            stagger['longname'] = 'u'
        if any( [ key in longname for key in v_keywords ] ):
            stagger['longname'] = 'v'

    # Return any of the staggering methods that are not none and then do some sanity checking
    stagger_returns = [ stagger[stagger_name] for stagger_name in stagger if stagger[stagger_name] is not None ]
    if len( stagger_returns ) == 0:
        raise_error("Horizontal stagger not determined, default to t", 'WARNING')
        horizontal_stagger = 't'
    elif len(set(stagger_returns)) > 1:
        print stagger_returns
        for i in stagger:
            print i, stagger[i]
        raise_error("Horizontal stagger inconsistent between methods")
    else: # All the methods are consistent
        horizontal_stagger = stagger_returns[0]

    return horizontal_stagger

def deduce_vertical_stagger(variable, filename):
    """Determines on which point of the vertical grid the variable lives

       Inputs:
           variable (xarray variable) : Contains all the coordinates of the given file
                                      : Note that this assumes one variable per file
       Outputs:
           vertical_stagger   (str)   : Point on the vertical grid, possible values t, w 
    """
    coords = variable.coords
    # Only depthw is defined at the interface
    if 'depthw' in coords:
        vertical_stagger = 'w'
    else:
        vertical_stagger = 't'

    return vertical_stagger

def apply_mask(vardat, horizontal_stagger, vertical_stagger, nemo_grid, field_type, misval = -1.e20):
    """
    Figure out which mask to use and set masked places to misval
    Inputs:
        vardat             (numpy array) : Actual unmasked data
        horizontal_stagger (str)         : Horizontal grid of the variable
        vertical_stagger   (str)         : Vertical grid of the variable
        nemo_grid          (xarray data) : Contains nemo grid from mesh_mask file
        field_type         (str)         : Type of field to be masked
        misval             (real)        : Missing value to use for masked fields
    Outputs:
        var_masked         (real)        : Array with masked value set to misval
    """
    if   field_type == 'timeseries':
        return vardat
    elif field_type in ['x-section', 'y-section']:
        # We don't have a good way to deal with this other than assuming that 0. is a missing value
        return np.where( vardat == 0., misval, vardat )
    elif field_type == '2d':
        if  horizontal_stagger == 't':
            mask = nemo_grid['tmask'][0,0,...]
        elif horizontal_stagger == 'u':
            mask = nemo_grid['umask'][0,0,...]
        elif horizontal_stagger == 'v':
            mask = nemo_grid['vmask'][0,0,...]
    elif field_type == '3d':
        if  horizontal_stagger == 't':
            mask = nemo_grid['tmask'][0,...]
        elif horizontal_stagger == 'u':
            mask = nemo_grid['umask'][0,...]
        elif horizontal_stagger == 'v':
            mask = nemo_grid['vmask'][0,...]
    return np.where( mask == 0., misval, vardat )

def raise_error(message, err_type = 'WARNING'):
    """
    Raise an error or a warning with the option to allow all warnings to be exceptions
    Inputs:
        message    (str)  : A message string explaining the reason for failure
        err_type   (str)  : Can be FATAL or WARNING
        strictfail (bool) : If true, all warnings treated as fatal
    """
    global strictfail
    err_type = err_type.upper()
    if strictfail or err_type == 'FATAL':
        raise Exception(message)
    elif err_type == 'WARNING':
        warnings.warn(message)
    else:
        raise Exception("Unknown error type: %s in raise_error" % err_type)
    return

if __name__ == '__main__':
    nemo_to_cmor('CMIP6_Omon.json', 'thetao', 'K', 'sc_rc2-hist_1980_2014_1m_grid_t_votemper.nc.001', 'votemper')
    #nemo_to_cmor('CMIP6_Oday.json', 'tos', 'degC', 'sc_rc2-hist_1980_2014_1d_grid_t_tos.nc.001', 'tos')
