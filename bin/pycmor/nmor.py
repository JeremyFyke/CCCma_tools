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

def nemo_to_cmor(cmortable, cmorvar, cccunits, cccts, cccvar, nemo_grid, positive='down',
                 ccchistory=None, ccccomment=None):
    """Read a CCCma timeseries, define grids, and pass to CMOR

       Inputs:
          cmortable  (str)    : The CMOR table being used (e.g. 'CMIP6_Omon.json')
          cmorvar    (str)    : The CMOR variable name (e.g. 'thetao')
          cccunits   (str)    : Units of the data provided in cccts/cccvar (e.g. 'K').
          cccts      (str)    : filename (or fullpath) of the nemo netcdf timeseries.
          cccvar     (str)    : The CCCma variable name, as found in the cccts file.
          nemo_grid  (xarray) : Dataset with grid-related variables
          positive   (str)    : 'up' or 'down' for fluxes
          ccchistory (str)    : Operations on original vars to get the cccvar
          ccccomment (str)    : Additional comments
      Outputs:
          CMOR output is written to stdout/stderr
          If successfull, the CMORized file will appear in the CMIP6 directory.
    """

    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Load & setup CMOR tables
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
  
    # CMOR tables location and setup
    cmor.setup(inpath='cmip6-cmor-tables/Tables',netcdf_file_action=cmor.CMOR_REPLACE_4)

    # This is the PCMDI example dummy "static" table, it does not contain CCCma specific data.
    cmor.dataset_json("cccma_user_input.json")
    #cmor.dataset_json("common_user_input.json")

    tables = []
    a = cmor.load_table("CMIP6_grids.json")
    tables.append(a)
    tables.append(cmor.load_table(cmortable))
    #print 'Tables ids:', tables

    cmor.set_table(tables[0])

    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Open NEMO file and parse grid dimensions
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Load the grid dimension data from NEMO time-series (cccts file) using xarray
    # Actual data and times will be read later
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
        raise Exception("Unknown field type")

    # Determine which grid this variable lives on
    hor_stagger = None
    ver_stagger = None
    if field_type != 'timeseries':
        if has_z :
            hor_stagger = deduce_horizontal_stagger(cmorvar, cccts, has_z)
            ver_stagger = deduce_vertical_stagger(cmorvar, cccts)
        else:
            hor_stagger = deduce_horizontal_stagger(cmorvar, cccts, has_z)        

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

    if has_z:
        depth_coords = dr.depth_var.values # depths
        # This next part needs some work
        # For a t-grid, the cell bounds are top and bottom interface of the column
        # For a w-grid it should be the t-grid shited by one?
        idep = cmor.axis(table_entry='depth_coord',
                         units='m', coord_vals=depth_coords,
                         cell_bounds=np.append(0.,depth_coords[-1])

    # Time axis
    cmor.set_table(tables[1]) # the actual CMOR table being used, e.g. Omon
    itime = cmor.axis(table_entry='time',
                      units=dr.time_counter.units)
    if   field_type == '3d':
        axes=[itime, idep, grid_id]
    elif field_type == '2d': 
        axes=[itime, grid_id]
    elif field_type == 'timeseries':
        axes=[itime]

    varid = cmor.variable(cmorvar, cccunits, axes, positive=positive,
                          original_name=cccvar, history=ccchistory, 
                          comment=ccccomment, missing_value=-1.e20)
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Do the CMOR writing
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    for i in range(12): #len(dr.time_counter.values)):
        print "Writing time chunk", i
        vardat = dr[cccvar][i,...].values
        blist=[(dr.time_counter_bnds.values[i][0],dr.time_counter_bnds.values[i][1])]
        cmor.write(varid, vardat, 1, time_vals=dr.time_counter.values[i],
                   time_bnds=blist)
    cmor.close()

def deduce_horizontal_stagger(variable, filename, has_z):
    """Determine where on the horizontal grid the variable exists

       For a 2d variable, at CCCma all variables in a file exist on the same grid for the ocean
       model. For a 3d variable a second consistency check is done by ensuring that the last letter
       of the 'depth' variable denotes the same grid.
    """
    ## First see if we can deduce the grid from the filename
    # Define the filenames corresponding to the t, u, and v points
    t_grid_names = ['grid_t', 'grid_w', 'ptrc_t', 'diad_t']
    u_grid_names = ['grid_u']
    v_grid_names = ['grid_v']
    f_grid_names = [None]
    stagger_from_name = None

    # Check to see if the filename matches any of the known grid conventions
    for file_id in t_grid_names:
        if file_id in filename:
            stagger_from_name = 't'
            break
    for file_id in u_grid_names:
        if file_id in filename:
            stagger_from_name = 'u'
            break
    for file_id in v_grid_names:
        if file_id in filename:
            stagger_from_name = 'v'
            break
    for file_id in f_grid_names:
        if file_id in filename:
            stagger_from_name = 'f'
            break

    # NEMO appends a u, v, t, or w to the vertical coordinate 'depth' depending on the variable type
    depth_names = ['deptht','depthu','depthv','depthw']
    stagger_from_depth = None
    if has_z:
        for depth_name in depth_names:
            if depth_name in coords:
                stagger_from_depth = depth_name[-1]
                # depthw seems like it always corresponds to the horizontal t-point
                if stagger_from_depth = 'w':
                    stagger_from_depth = 't':
                break

    # Do some sanity checking
    if stagger_from_name is None and stagger_from_depth is None:
        raise Exception("Could not determine horizontal staggering of variable")
    if stagger_from_name is not None and stagger_from_depth is not None:
        if stagger_from_name != stagger_from_depth:
            raise Exception(
                          "Horizontal staggering inconsistent between depth variable and filename"
                           )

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

if __name__ == '__main__':
    nemo_to_cmor('CMIP6_Omon.json', 'thetao', 'K', 'sc_rc2-hist_1980_2014_1m_grid_t_votemper.nc.001', 'votemper')
    #nemo_to_cmor('CMIP6_Oday.json', 'tos', 'degC', 'sc_rc2-hist_1980_2014_1d_grid_t_tos.nc.001', 'tos')
