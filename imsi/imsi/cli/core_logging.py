import logging
import os

import sys

def cli_logger_file(path):

    path = str(path)

    if not os.path.exists(path):
        raise FileNotFoundError(f"ERROR: can't write log file to path {path}")

    cli_logger = logging.getLogger('imsi-cli')

    if cli_logger.hasHandlers():
        cli_logger.handlers.clear()

    log_file = os.path.join(path, '.imsi-cli.log')

    # instantiate log config
    fh = logging.FileHandler(log_file)
    formatter = logging.Formatter(
        fmt='%(asctime)s - %(thread)d - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%dT%H:%M:%S%z'
        )
    fh.setFormatter(formatter)
    cli_logger.addHandler(fh)
    cli_logger.setLevel(logging.INFO)

    return cli_logger