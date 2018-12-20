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

def nemo_to_cmor(cmortable, cmorvar, cccunits, cccts, cccvar, positive='down',
                 user_f='cccma_user_input.json', ccchistory=None, ccccomment=None):
    """Read a CCCma timeseries, define grids, and pass to CMOR

       Inputs:
          cmortable  (str) : The CMOR table being used (e.g. 'CMIP6_Omon.json')
          cmorvar    (str) : The CMOR variable name (e.g. 'thetao')
          cccunits   (str) :  Units of the data provided in cccts/cccvar (e.g. 'K').
          cccts      (str) : filename (or fullpath) of the nemo netcdf timeseries.
          cccvar     (str) : The CCCma variable name, as found in the cccts file.
          positive   (str) : 'up' or 'down' for fluxes
          user_f     (str) : filename (or fullpath) of the user json file to be used by cmor
          ccchistory (str) : Operations on original vars to get the cccvar
          ccccomment (str) : Additional comments
      Outputs:
          CMOR output is written to stdout/stderr
          If successfull, the CMORized file will appear in the CMIP6 directory.
    """

    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Load & setup CMOR tables
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
  
    # CMOR tables location and setup
    cmor.setup(inpath='cmip6-cmor-tables/Tables',netcdf_file_action=cmor.CMOR_REPLACE_4)

    # Define user json file
    cmor.dataset_json(user_f)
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
 
    if 'x' and 'y' in dr.dims:
    # Data contains x & y dimensions  
        lat_coords = dr.nav_lat.values  # 2d irregular grid
        lon_coords = dr.nav_lon.values  # 2d irregular grid
        x = dr.x.values                 # these are 1d indices
        y = dr.y.values                 # these are 1d indices


        ilat = cmor.axis(table_entry= 'j_index',
                         units='1', coord_vals=y)
        ilon = cmor.axis(table_entry= 'i_index',
                         units= '1', coord_vals=x)

        grid_id = cmor.grid([ilat, ilon], lat_coords, lon_coords)

    # Time axis
    cmor.set_table(tables[1]) # the actual CMOR table being used, e.g. Omon
    itime = cmor.axis(table_entry='time',
                     units=dr.time_counter.units)

    # Depth axis, if applicable:
    if 'nav_lon' and 'nav_lat' and 'deptht' in dr.coords:
    # Data contains x,y,z,t dimensions  
        print "3d x,y,z,t field"
        depth_coords = dr.deptht.values # depths
        idep = cmor.axis(table_entry='depth_coord',
                         units='m', coord_vals=depth_coords,
                         cell_bounds=np.append(depth_coords,depth_coords[-1]+500))

        # Define CMOR variable
        print cmorvar, cccunits
        axes=[itime, idep, grid_id]
        varid = cmor.variable(cmorvar, cccunits, [itime, idep, grid_id])
    elif 'nav_lon' and 'nav_lat' and 'time_counter' in dr.coords and len(dr.nav_lon)>1:
    # The >1 condition above is because even 1d timseries files have x,y defined for some reason.
    # Data contains x,y,t dimension
        axes=[itime, grid_id]
        print "2d x,y,t field"

    elif 'time_counter' in dr.coords:
    # Data contains only t dimension
        axes=[itime]
        print "time axis only"

    varid = cmor.variable(cmorvar, cccunits, axes, positive=positive,
                          original_name=cccvar, history=ccchistory, 
                          comment=ccccomment, 
                          missing_value=0.0 # this is a TERRIBLE assumption and should be replace with proper masking ASAP. But mostly works :).
                         )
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

if __name__ == '__main__':
    nemo_to_cmor('CMIP6_Omon.json', 'thetao', 'K', 'sc_rc2-hist_1980_2014_1m_grid_t_votemper.nc.001', 'votemper')
    #nemo_to_cmor('CMIP6_Oday.json', 'tos', 'degC', 'sc_rc2-hist_1980_2014_1d_grid_t_tos.nc.001', 'tos')
