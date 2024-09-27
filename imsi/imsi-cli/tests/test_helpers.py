import socket
import subprocess
import imsi_setup

# Function to check if a host is available
def is_host_available(host: str, port: int = 22, timeout: int = 5) -> bool:
    """Check if a host is available by trying to connect to a given port."""
    try:
        socket.setdefaulttimeout(timeout)
        with socket.create_connection((host, port)):
            return True
    except (socket.timeout, socket.error):
        return False


def branch():
    return "imsi-integration"

def repo():
    repos = {
        "gitlab.com": "git@gitlab.com:nannau/CanESM5.git",
        "gitlab.science.gc.ca": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
    }
    return (
        repos["gitlab.science.gc.ca"]
        if is_host_available("gitlab.science.gc.ca")
        else repos["gitlab.com"]
    )


def run_imsi_setup(repo, test_branch, fetch_method="clone", runid="test-imsi-run"):
    test_run = (
        f"imsi setup --fetch_method={fetch_method} --repo={repo} --ver={test_branch} "
        f"--exp=cmip6-piControl --model=canesm51_p1 --seq=maestro --runid={runid}"
    )
    result = subprocess.run(test_run, shell=True, capture_output=True, text=True)

    if "ValueError" in result.stderr:
        raise ValueError(result.stderr)

def run_imsi_setup_ver_none(repo, fetch_method="copy", runid="test-imsi-run"):
    test_run = (
        f"imsi setup --fetch_method={fetch_method} --repo={repo} "
        f"--exp=cmip6-piControl --model=canesm51_p1 --seq=maestro --runid={runid}"
    )
    result = subprocess.run(test_run, shell=True, capture_output=True, text=True)

    if "ValueError" in result.stderr:
        raise ValueError(result.stderr)