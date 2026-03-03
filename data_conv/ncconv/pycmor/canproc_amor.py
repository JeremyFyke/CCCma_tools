import cmor
import json
import xarray as xr
import numpy as np

from pathlib import Path


def load_user_input(user_f: Path) -> dict:
    """Load CMOR user input JSON."""
    with open(user_f, "r") as f:
        return json.load(f)


def load_cmor_tables(cmortable: Path, project: str = "CMIP6") -> dict:
    """Load CMOR tables for grids + variable table."""
    return {
        "grids": cmor.load_table(f"{project}_grids.json"),
        "cmortable": cmor.load_table(str(cmortable)),
    }


def get_time_sample_points(time):
    """Compute midpoints between adjacent time points."""
    mids = []
    for t0, t1 in zip(time[:-1], time[1:]):
        mids.append(t0 + (t1 - t0) / 2)
    return np.array(mids)


def center_times(times):
    """Given an array of time bounds, return the centered time values."""
    centered = []
    for idx in range(len(times) - 1):
        centered.append((times[idx] + times[idx + 1]) / 2)
    return centered


def define_axes(data, bounds, dimension_str: str, user_input: dict) -> list[int]:
    """Define CMOR axes for time, level, latitude, and longitude."""

    axes: list[int] = []

    dims = dimension_str.split()

    def find_dim(substring: str) -> str:
        dim = next((d for d in dims if substring in d), None)
        #if dim is None:
        #    raise ValueError(
        #        f"No dimension containing '{substring}' found in CMOR dimensions: {dimension_str}"
        #    )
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

    # ---- Vertical axis -----------------------------------------------------
    if "level" in data.dims:
        # CMOR dimension names from table
        plev_table_entry = find_dim("plev")
        if plev_table_entry is None:
            pass
        else:
            ilev = cmor.axis(
                table_entry=plev_table_entry,
                units=data["level"].attrs.get("units"),
                coord_vals=data["level"].values,
                cell_bounds=bounds.get("level_bnds"),
            )
            axes.append(ilev)

    # ---- Latitude ----------------------------------------------------------
    if "lat" in data.dims:
        ilat = cmor.axis(
            table_entry="latitude",
            units="degrees_north",
            coord_vals=data["lat"].values,
            cell_bounds=bounds.get("lat_bnds")
        )
        axes.append(ilat)

    # ---- Longitude ---------------------------------------------------------
    if "lon" in data.dims:
        ilon = cmor.axis(
            table_entry="longitude",
            units="degrees_east",
            coord_vals=data["lon"].values,
            cell_bounds=bounds.get("lon_bnds"),
        )
        axes.append(ilon)

    return axes


def get_time_axes(data) -> list[str]:
    """Return a list of dimensions that look like time axes."""
    return [dim for dim in data.dims if dim.startswith("time")]


def write_variable(data, varid, deflate: int, user_input: dict):
    """Write CMOR variable data, handling time axis if present."""
    if deflate > 1:
        cmor.set_deflate(varid, True, True, deflate)

    # figure out if the time axis is time or time1 etc
    time_axes = get_time_axes(data)

    if time_axes:  # one or more time axes exist
        for tdim in time_axes:
            #time_midpoint = get_time_sample_points(data[tdim].values)
            time_midpoint = center_times(data[tdim].values)
            cmor.write(
                varid,
                data.values,
                time_vals=time_midpoint,
                time_bnds=data[tdim].values,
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
    deflate: int = 1,
) -> bool:
    """
    Minimal CMORization for 2D gridded data.
    Assumes incoming data already has lat/lon/time with no preprocessing needed.
    """
    # Load tables
    tables = load_cmor_tables(cmortable, project=project)
    table_data = load_user_input(cmortable)
    cmor.set_table(tables["cmortable"])

    # Load data
    ds = xr.open_dataset(cccts_file, engine="netcdf4", decode_times=False)

    # find rows where left bound > right bound (i.e. wrap around)
    if "lon_bnds" in ds:
        lon_bnds = ds["lon_bnds"].values.transpose()
        mask = lon_bnds[:, 0] > lon_bnds[:, 1]
        lon_bnds[mask, 0] -= 360.0
    else:
        # Zonal fields
        lon_bnds = None

    bounds = {
        "lat_bnds": ds["lat_bnds"].values.transpose(),
        "lon_bnds": lon_bnds,
        "level_bnds": ds["level_bnds"].values.transpose() if "level_bnds" in ds else None,
    }

    data = ds[cccvar]
    # Metadata
    units = data.attrs.get("units", "1")
    misval = 1.0e20

    #Get dimensions
    dimensions_str = table_data['variable_entry'][cmorvar]['dimensions']
    if isinstance(dimensions_str, list):
        # CMIP7 CMOR tables introduced dimensions as a list of strings.
        # Code downstream of here assumes it's a space-delimited string (as for CMIP6).
        dimensions_str = ' '.join(dimensions_str)

    # Define axes
    axes = define_axes(data, bounds, dimensions_str, user_input)

    d = {
        'original_name'     : cccvar
    ,   'missing_value'     : misval
    }

    if table_data['variable_entry'][cmorvar]['positive'] not in ['']:
        # In the data request, the 'positive' attribute of CMORvar items
        # is one of:
        #   ['', 'up', 'down']
        # http://clipc-services.ceda.ac.uk/dreq/u/ATTRIBUTE::CMORvar.positive.html
        #
        # By setting the 'positive' parameter in the call to cmor.variable(),
        # we tell CMOR what direction corresponds to positive in the data
        # array. CMOR then looks at the requested direction, which is given by
        #   d_table[cmortable]['variable_entry'][cmorvar]['positive']
        # (i.e. it's given by the data request) and flips the sign if
        # necessary.
        #
        # Our practice is that the field passed to CMOR should already have
        # the correct sign (i.e. if the field in the ccc time series files did
        # not have the correct sign, then an optional deck should have been
        # used to give it the correct sign). So here we set "positive" equal
        # to the requested value. This will prevent CMOR from altering the
        # sign of the field.
        #
        # Note, this is only an issue for variables that have 'up' or 'down'
        # specified for the 'positive' parameter. For variables that don't have
        # a prescribed value of 'positive' this is not an issue.

        positive = table_data['variable_entry'][cmorvar]['positive']
        assert positive in ['up', 'down'], 'value not allowed: positive=' + positive
        d.update({'positive' : positive})

    # Define CMOR variable
    varid = cmor.variable(
        cmorvar,
        units,
        axes,
        **d
    )

    # Write data
    write_variable(data, varid, deflate, user_input)

    cmor.close()
    return True
