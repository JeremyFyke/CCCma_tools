import logging
from pathlib import Path


def _get_logger(logger_name: str, path: Path, filename: str, hidden=True, level=logging.INFO):
    # Return a logging.Logger with the name `logger_name` set at logging
    # level `level`. The log file will be written to the full path
    # constructed from `path / filename`. The `filename` must end with
    # extension `.log`. The `hidden=True` flag ensures that the filename
    # begins with a period (`.`) (conversely, ensures it is not included
    # if `hidden=False`).

    if not path.exists():
        raise FileNotFoundError(f"ERROR: can't write log file to path {path}")
    if not filename.endswith('.log'):
        raise ValueError('filename must end with .log')

    logger = logging.getLogger(logger_name)
    if logger.hasHandlers():
        logger.handlers.clear()

    if hidden:
        basename = f".{filename}" if not filename.startswith('.') else filename
    else:
        basename = filename.lstrip('.')

    formatter = logging.Formatter(
        fmt='%(asctime)s - %(thread)d - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%dT%H:%M:%S%z'
        )

    # instantiate log config
    fh = logging.FileHandler(str(path / basename))
    fh.setFormatter(formatter)
    logger.addHandler(fh)
    logger.setLevel(level)

    return logger


def setup_logger_file(path: Path):
    """Return the imsi setup logger"""
    return _get_logger('imsi-setup', path, '.imsi-setup.log', hidden=True, level=logging.DEBUG)


def cli_logger_file(path):
    """Return the imsi cli logger"""
    return _get_logger('imsi-cli', path, '.imsi-cli.log', hidden=True, level=logging.INFO)
