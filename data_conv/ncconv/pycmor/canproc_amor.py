import cmor
import json
import xarray as xr
import numpy as np

from pathlib import Path


def load_user_input(user_f: Path) -> dict:
    """Load CMOR user input JSON."""
    with open(user_f, "r") as f:
        return json.load(f)

def get_bnds(arr):
    """Given an array of coordinate values, return the corresponding bounds.

    This is a simple method that creates bounds by averaging consecutive values.
    For proper hybrid level bounds, use the alevel_bnd array from the input data instead.

    Parameters
    ----------
    arr : numpy.ndarray
        1D array of coordinate values

    Returns
    -------
    numpy.ndarray
        2D array of shape (len(arr), 2) with bounds for each coordinate value
    """
    # Compute midpoints between consecutive values
    bnds = []
    for i in range(len(arr)-1):
        bnds.append([arr[i], arr[i+1]])
    # For the last value, use spacing from previous pair
    if len(arr) > 1:
        spacing = arr[-1] - arr[-2]
        bnds.append([arr[-1], arr[-1] + spacing])
    else:
        bnds.append([arr[0], arr[0] + 1.0])
    return np.array(bnds)


def load_cmor_tables(cmortable: Path, project: str = "CMIP6") -> dict:
    """Load CMOR tables for grids + variable table."""
    return {
        "grids": cmor.load_table(f"{project}_grids.json"),
        "cmortable": cmor.load_table(str(cmortable)),
    }


def sanitize_nonfinite(arr: np.ndarray, fill_value: float = 1.0e20) -> np.ndarray:
    """Replace NaN/Inf with a finite fill value for CMOR compatibility."""
    out = np.asarray(arr, dtype=np.float32)
    return np.nan_to_num(out, nan=fill_value, posinf=fill_value, neginf=-fill_value)


def define_axes(data, bounds, dims: list, user_input: dict) -> tuple[list[int], dict, dict]:
    """Define CMOR axes for time, level, latitude, and longitude.

    Returns:
        axes: list of CMOR axis IDs
        axis_dict: dict mapping dimension name to axis ID
        zfactor_axes: dict storing vertical axis IDs for later zfactor calls
    """

    axes: list[int] = []
    axis_dict: dict = {}
    zfactor_axes: dict = {}

    def find_dim(substring: str) -> str:
        dim = next((d for d in dims if substring in d), None)
        return dim

    # ---- Time axis ---------------------------------------------------------
    if "time" in data.dims:
        # CMOR dimension names from table
        time_table_entry = find_dim("time")
        itime = cmor.axis(
            table_entry=time_table_entry,
            units=data["time"].attrs.get("units"),
        )
        axes.append(itime)
        axis_dict['time'] = itime

    # ---- Vertical axis (pressure levels) -----------------------------------
    if "plev" in data.dims:
        # CMOR dimension names from table
        plev_table_entry = find_dim("plev")
        iplev = cmor.axis(
            table_entry=plev_table_entry,
            units=data["plev"].attrs.get("units"),
            coord_vals=data["plev"].values,
        )
        axes.append(iplev)
        axis_dict['plev'] = iplev

    if "sdepth" in data.dims:
        sdepth_table_entry = find_dim("sdepth")

        sdepth_bnds = bounds.get("sdepth_bnds")
        if sdepth_bnds is None:
            sdepth_bnds = get_bnds(data["sdepth"].values)

        if sdepth_table_entry is not None:
            isdepth = cmor.axis(
                table_entry=sdepth_table_entry,
                units=data["sdepth"].attrs.get("units"),
                coord_vals=data["sdepth"].values,
                cell_bounds=sdepth_bnds
            )
            axes.append(isdepth)
            axis_dict['sdepth'] = isdepth

    # ---- Vertical axis (model/hybrid levels) --------------------------------
    if "alevel" in data.dims or "alevhalf" in data.dims:
        # CMOR dimension names from table
        alev_dim = find_dim("alev")
        alev_table_entry = data[alev_dim].attrs.get("CMIP7_coordinate", None)
        if alev_table_entry:
            alevel_bnds = bounds.get("alevel_bnds")
            if alevel_bnds is None:
                alevel_bnds = get_bnds(data[alev_dim].values)

            ialev = cmor.axis(
                table_entry=alev_table_entry,
                units=data[alev_dim].attrs.get("units"),
                coord_vals=data[alev_dim].values,
                cell_bounds=alevel_bnds
            )
            axes.append(ialev)
            axis_dict[alev_dim] = ialev
            zfactor_axes[alev_dim] = ialev  # Store for zfactor definition

    # ---- Latitude ----------------------------------------------------------
    if "lat" in data.dims:
        ilat = cmor.axis(
            table_entry="latitude",
            units="degrees_north",
            coord_vals=data["lat"].values,
            cell_bounds=bounds.get("lat_bnds")
        )
        axes.append(ilat)
        axis_dict['lat'] = ilat

    # ---- Longitude ---------------------------------------------------------
    if "lon" in data.dims:
        ilon = cmor.axis(
            table_entry="longitude",
            units="degrees_east",
            coord_vals=data["lon"].values,
            cell_bounds=bounds.get("lon_bnds")
        )
        axes.append(ilon)
        axis_dict['lon'] = ilon

    # ---- Vegetation or Land Cover type----------------------------------------
    if "vegtype" in data.dims:
        vtype_table_entry = find_dim("vegtype")
        iveg = cmor.axis(
            table_entry=vtype_table_entry,
            units="",
            coord_vals=data["vegtype"].values,
         )
        axes.append(iveg)
        axis_dict['vegtype'] = iveg

    return axes, axis_dict, zfactor_axes


def get_time_axes(data) -> list[str]:
    """Return a list of dimensions that look like time axes."""
    return [dim for dim in data.dims if dim.startswith("time")]


def write_variable(data, varid, time_bounds, time_values, deflate: int, user_input: dict):
    """Write CMOR variable data, handling time axis if present."""
    if deflate > 1:
        cmor.set_deflate(varid, True, True, deflate)
        # Example for enabling Zstandard compression
        # Disable default deflation first
        #cmor.set_deflate(varid, False, False, 0)
        # Enable Zstandard with a specific level
        #cmor.set_zstandard(level=3)

    # figure out if the time axis is time or time1 etc
    time_axes = get_time_axes(data)

    if time_axes:  # one or more time axes exist
        cmor.write(
            varid,
            data.values,
            time_vals=time_values,
            time_bnds=time_bounds,
        )
    else:  # fixed field (no time axis)
        cmor.write(varid, data.values)


def agcm_to_cmor(
    project: str,
    cmortable: Path,
    cmorvar: str,
    cccts_file: Path,
    cccvar: str,
    user_input: dict,
    ps_file: Path | None = None,
    deflate: int = 1,
) -> bool:
    """
    Assumes incoming data already has lat/lon/time with no preprocessing needed.

    For variables with a hybrid vertical coordinate (alevel dimension), ps_file
    must be provided — a NetCDF file containing surface pressure (ps) with
    dimensions (time, lat, lon) and units of Pa.
    """
    tables = load_cmor_tables(cmortable, project=project)
    table_data = load_user_input(cmortable)
    cmor.set_table(tables["cmortable"])

    ds = xr.open_dataset(cccts_file, engine="netcdf4", decode_times=False)

    # find rows where left bound > right bound (i.e. wrap around)
    if "lon_bnds" in ds:
        lon_bnds = ds["lon_bnds"].values.transpose()
        mask = lon_bnds[:, 0] > lon_bnds[:, 1]
        lon_bnds[mask, 0] -= 360.0
    else:
        lon_bnds = None

    bounds = {
        "lat_bnds": ds["lat_bnds"].values.transpose() if "lat_bnds" in ds else None,
        "lon_bnds": lon_bnds,
        "level_bnds": ds["level_bnds"].values.transpose() if "level_bnds" in ds else None,
    }

    if "alevel_bnd" in ds:
        alevel_bnd = ds["alevel_bnd"].values  # shape (n+1,)
        bounds["alevel_bnds"] = np.column_stack([alevel_bnd[:-1], alevel_bnd[1:]])  # shape (n, 2)

    # Obtain time values if present
    if "time_bnds" in ds:
        time_bounds = ds["time_bnds"].values.transpose()
        time_values = ds["time"].values
    else:
        time_bounds = None
        time_values = None

    data = ds[cccvar]
    units = data.attrs.get("units", "1")
    misval = 1.0e20

    data = data.fillna(misval)

    dimensions_str = table_data['variable_entry'][cmorvar]['dimensions']
    if isinstance(dimensions_str, list):
        dimensions_str = ' '.join(dimensions_str)
    dims_req = dimensions_str.split()

    axes, axis_dict, zfactor_axes = define_axes(data, bounds, dims_req, user_input)

    time_dim_entry = next((d for d in dims_req if d.startswith("time")), "time")

    d = {
        'original_name'     : cccvar
    ,   'missing_value'     : misval
    }

    if table_data['variable_entry'][cmorvar]['positive'] not in ['']:
        positive = table_data['variable_entry'][cmorvar]['positive']
        assert positive in ['up', 'down'], 'value not allowed: positive=' + positive
        d.update({'positive' : positive})

    ps_zfactor_id = None
    ps_values = None

    # Define zfactors for hybrid vertical coordinate if present
    level_dim_entry = next((d for d in dims_req if d.startswith("alev")), None)
    if level_dim_entry:
        include_a = False
        if ps_file is None:
            raise ValueError("ps_file must be provided for model level variables")
        ps = xr.open_dataset(ps_file, engine="netcdf4", decode_times=False)['ps']  # shape (time, lat, lon)
        ialev = zfactor_axes[level_dim_entry]

        if 'b' not in ds:
            raise ValueError("Input data must contain 'b' coefficients for hybrid vertical coordinate")

        b  = ds['b'].values
        b = sanitize_nonfinite(b)

        if level_dim_entry == 'alevhalf':
            ap_name = 'a_half'
            b_name  = 'b_half'
            b_bnds  = None
        else:
            ap_name = 'a'
            b_name  = 'b'
            b_bnds  = get_bnds(b)
            b_bnds  = sanitize_nonfinite(b_bnds)

        if include_a:
            if 'ap' not in ds:
                raise ValueError("Input data must contain 'ap' coefficients for hybrid vertical coordinate")
            ap = ds['ap'].values
            ap = sanitize_nonfinite(ap)
            if level_dim_entry == 'alevhalf':
                ap_bnds = None
            else:
                ap_bnds = get_bnds(ap)
                ap_bnds = sanitize_nonfinite(ap_bnds)

            cmor.zfactor(
                zaxis_id=ialev,
                zfactor_name=ap_name,
                axis_ids=[ialev],
                zfactor_values=ap,
                zfactor_bounds=ap_bnds,
            )

        cmor.zfactor(
            zaxis_id=ialev,
            zfactor_name=b_name,
            axis_ids=[ialev],
            zfactor_values=b,
            zfactor_bounds=b_bnds,
        )

        cmor.zfactor(
            zaxis_id=ialev,
            zfactor_name='p0',
            units='Pa',
            zfactor_values=1e5,
        )

        zfactor_time_map = {"time": "ps", "time1": "ps1", "time2": "ps2"}
        zfactor_name_ps = zfactor_time_map.get(time_dim_entry, "ps")
        ps_zfactor_id = cmor.zfactor(
            zaxis_id=ialev,
            zfactor_name=zfactor_name_ps,
            units='Pa',
            axis_ids=[axis_dict['time'], axis_dict['lat'], axis_dict['lon']],
        )
        ps_values = sanitize_nonfinite(ps.values)

    varid = cmor.variable(
        cmorvar,
        units,
        axes,
        **d
    )
    write_variable(data, varid, time_bounds, time_values, deflate, user_input)

    if ps_zfactor_id is not None and ps_values is not None:
        cmor.write(
            ps_zfactor_id,
            ps_values,
            time_vals=time_values,
            time_bnds=time_bounds,
            store_with=varid,
        )

    cmor.close()
    return True
