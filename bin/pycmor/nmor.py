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
import nmor_types
from nmor_types import nmor_var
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
    nmor_types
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

    cmor.set_table(tables[0])

    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Open NEMO file and parse grid dimensions
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Load the NEMO grid definition file
    try:
        print(nemo_grid_file)
        nemo_grid = xr.open_dataset(nemo_grid_file)
        # Here we don't strip out the last z level because it is necessary to calculate the correct cell bound for the depth cordinate
        nemo_grid = strip_extra_row_cols(nemo_grid, has_x = True, has_y = True, has_z = False)
    except Exception as exc:
        print traceback.format_exc()
        print exc
        raise ValueError("Could not open NEMO mesh_mask file: {}".format(nemo_grid_file))

    # Load the grid dimension data from NEMO time-series (cccts file) using xarray
    # Actual data and times will be read later
    #   - Before progressing make sure there isn't a cached dr lying around.
    #     Instead of doing this, we could instead do some explicit garbage
    #     collecting when a cmor exception is thrown, but this will work for now

    # Load the variable into the 'nmor_var' class which contains the xarray dataset and additional
    # grid information
    # ashao: @Clint I wonder now because if because I'm constructing a new variable if we'll still
    # run into the xarray issue. Was there a repeatable case?
    dr = nmor_var(cccts,cccvar)
    dr.vardata = strip_extra_row_cols(dr.vardata, dr.has_x, dr.has_y, dr.has_z, zvar = dr.depth_var)
    if not cccvar in dr.vardata.variables:
        dr.vardata.close()
        dr.vardata = xr.open_dataset(cccts, decode_times=False)

    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Define grid & variable using CMOR table properties
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # horizontal axes
    # For the NEMO tripolar grid we need to define the index axes first, and
    # then define the actual grid with 2D lon/lat using cmor.grid.

    if dr.has_x:
        lon_coords = np.mod(dr.vardata.nav_lon.values,360.)
        x = dr.vardata.x.values
        ilon = cmor.axis(table_entry= 'i_index',
                         units= '1', coord_vals=x)
    if dr.has_y:
        lat_coords = dr.vardata.nav_lat.values
        y = dr.vardata.y.values
        ilat = cmor.axis(table_entry= 'j_index',
                         units= '1', coord_vals=y)
    if dr.has_x and dr.has_y:
        # Data contains x & y dimensions and grid needs to be defined
        lat_vertices, lon_vertices = dr.calc_vertices(nemo_grid)
        lon_vertices = np.mod(lon_vertices,360)
        grid_id = cmor.grid([ilat, ilon], lat_coords, lon_coords, lat_vertices, lon_vertices)

    # Time axis
    cmor.set_table(tables[1]) # the actual CMOR table being used, e.g. Omon
    itime = cmor.axis(table_entry='time',
                      units=dr.vardata.time_counter.units)

    if dr.has_z:
        # Note here that the bottom level of all files is identically 0.
        depth_coords = dr.vardata[dr.depth_var].values # depths
        # For a t-grid, the cell bounds are top and bottom interface (w-points)
        if   dr.ver_stagger == 'w':
            cell_bounds = np.append(0.,nemo_grid['gdept_0'][0,:-1])
        elif dr.ver_stagger == 't':
            cell_bounds = np.append(0.,nemo_grid['gdepw_0'][0,1:])

        idep = cmor.axis(table_entry='depth_coord',
                         units='m', coord_vals=depth_coords,
                         cell_bounds=cell_bounds)
    else: # No z coordinate so reset the default 'positive' value to None
        positive = None

    if   dr.field_type == '3d':
        axes=[itime, idep, grid_id]
    elif dr.field_type == '2d':
        axes=[itime, grid_id]
    elif dr.field_type == 'timeseries':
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
        vardat = dr.vardata[cccvar][i,...].values
        blist=[(dr.vardata.time_counter_bnds.values[i][0], dr.vardata.time_counter_bnds.values[i][1])]
        cmor.write(varid, vardat, 1, time_vals=dr.vardata.time_counter.values[i], time_bnds=blist)

    # close CMOR and dataset
    dr.vardata.close()                  # explicit close is req'd to avoid caching issues
    cmor.close()

def strip_extra_row_cols( data, has_x, has_y, has_z, xvar = 'x', yvar = 'y', zvar = 'z', xidx = [0,361],
                          yidx = [291], zidx = [45] ):
    """
    Given an xarray object, strip out the leftmost and rightmost columns and bottom row of the data for
    2d and 3d files

    Inputs:
        data  (xarray dataset) : xarray dataset or variables
        has_x (bool)           : True if extra longitudes should be removed
        has_y (bool)           : True if extra latitude should be
        has_z (bool)           : True if extra depths should be removed
    Inputs (optional):
        NOTE: All values are set to default values for CanESM5 using the ORCA1 grid
        xvar  (str)            : Name of the zonal dimension variable
        yvar  (str)            : Name of the meridional dimension variable
        zvar  (str)            : Name of the vertical dimension variable
        xidx  (list)           : Indices to remove in the x-variable
        yidx  (list)           : Indices to remove in the y-variable
        zidx  (list)           : Indices to remove in the z-variable
    """

    # Create the dictionary of indexers to retain
    retain_idx = {}
    if has_x:
        retain_idx[xvar] = [ x for x in range(0,len(data[xvar])) if x not in xidx ]
    if has_y:
        retain_idx[yvar] = [ y for y in range(0,len(data[yvar])) if y not in yidx ]
    if has_z:
        retain_idx[zvar] = [ z for z in range(0,len(data[zvar])) if z not in zidx ]

    return data.isel(**retain_idx)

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
