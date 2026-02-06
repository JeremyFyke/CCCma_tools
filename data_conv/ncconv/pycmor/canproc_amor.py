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


def define_axes(data, bounds, user_input: dict) -> list[int]:
    """Define CMOR axes for lat, lon, time (if present)."""
    axes = []

    # if "time: point" appears in cell_methods, use time1
    time_dimension_name = "time1" if "time: point" in data.attrs.get("cell_methods", "") else "time"
    # Time axis
    if "time" in data.dims:
        itime = cmor.axis(
            table_entry=time_dimension_name,
            units=data.time.attrs.get("units", None),
        )
        axes.append(itime)

    # Latitude
    if "lat" in data.dims:
        ilat = cmor.axis(
            table_entry="latitude",
            units="degrees_north",
            coord_vals=data["lat"].values,
            cell_bounds=bounds["lat_bnds"]
        )
        axes.append(ilat)

    # Longitude
    if "lon" in data.dims:
        ilon = cmor.axis(
            table_entry="longitude",
            units="degrees_east",
            coord_vals=data["lon"].values,
            cell_bounds=bounds["lon_bnds"]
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
            time_midpoint = get_time_sample_points(data[tdim].values)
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
    cmor.set_table(tables["cmortable"])

    # Load data
    ds = xr.open_dataset(cccts_file, engine="netcdf4", decode_times=False)
    # find rows where left bound > right bound (i.e. wrap around)
    lon_bnds = ds["lon_bnds"].values.transpose()
    mask = lon_bnds[:, 0] > lon_bnds[:, 1]
    lon_bnds[mask, 0] -= 360.0

    bounds = {
        "lat_bnds": ds["lat_bnds"].values.transpose(),
        "lon_bnds": lon_bnds,
    }

    data = ds[cccvar]
    # Metadata
    units = data.attrs.get("units", "1")
    misval = 1.0e20

    # Define axes
    axes = define_axes(data, bounds, user_input)

    # Define CMOR variable
    varid = cmor.variable(
        cmorvar,
        units,
        axes,
        original_name=cccvar,
        missing_value=misval,
    )

    # Write data
    write_variable(data, varid, deflate, user_input)

    cmor.close()
    return True


if __name__ == "__main__":

    file_path_base = Path(
        "/space/hall5/sitestore/eccc/crd/ccrn/users/rvs001/store/canesm-processor/"
        "test/cmip6/jcl-diag-test-a-009_sample_output/diags"
    )
    base = Path("/home/rna001/DEVELOPMENT/i68/ncconv_subtree/ncconv")

    cmor_setup_config = {
        "inpath": str(base / "projects" / "CMIP6" / "cmor-tables"),
        "netcdf_file_action": cmor.CMOR_REPLACE_4,
    }

    user_f = base / "projects" / "CMIP6" / "cccma_user_input.json"

    # CMOR setup + user input happen BEFORE calling amor_to_cmor
    cmor.setup(**cmor_setup_config)
    cmor.dataset_json(str(user_f))
    user_input = load_user_input(user_f)

    var = "pr"
    for freq in ["3hr"]:
        freq_dir = file_path_base / freq

        agcm_to_cmor(
            cmortable=base / "projects" / "CMIP6" / "cmor-tables" / "CMIP6_Amon.json",
            cmorvar=var,
            cccts_file=freq_dir / f"{var}.nc",
            cccvar=var,
            user_input=user_input,
            deflate=1,
        )
