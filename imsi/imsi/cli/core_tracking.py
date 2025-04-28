import logging
from pathlib import Path



IMSI_STATEFUL_FOLDERS = ['src', 'config']

_logger_config = {
    'setup': {
        'logger_name': 'imsi-setup',
        'filename': '.imsi-setup.log',
        'hidden': True,
        'level': logging.DEBUG
    },
    'cli': {
        'logger_name': 'imsi-cli',
        'filename': '.imsi-cli.log',
        'hidden': True,
        'level': logging.INFO
    }
}


def _get_logger(logger_name: str=None, path: Path=None, filename: str=None,
                hidden=True, level=logging.INFO):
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


def get_imsi_logger(name, path):
    """Return an imsi logger of name `name` written to the log file `path`."""
    logger_settings = _logger_config[name]
    logger_settings['path'] = path
    return _get_logger(**logger_settings)


def log_setup_file(setup_path: Path, runid):
    """Log the setup command to the setup log file."""
    logger = get_imsi_logger('setup', setup_path)
    logger.info(f"🚀 IMSI setup for {runid} 🚀")
    input_args = ' '.join(sys.argv)
    logger.info(f"Setup command used:\n{input_args}")

def cli_logger_file(path):
    """Return the imsi cli logger"""
    return _get_logger('imsi-cli', path, '.imsi-cli.log', hidden=True, level=logging.INFO)
