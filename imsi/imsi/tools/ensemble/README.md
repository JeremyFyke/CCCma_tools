# Ensemble Tool

```
imsi ensemble --help
```

## Supported Configuration Formats

IMSI's ensemble tool currently supports `.yaml` and `.csv` configuration formats. The legacy `.txt` format is also supported, however users should note that white-space delimiting is inherently ambiguous, and so we urge users to use `.csv` format for their ensemble tables instead. Future versions of IMSI will deprecate `.txt` support. A  `DeprecationWarning` is raised whenever a `.txt` table is used.

### High level config: The entry config

Calling the ensemble tool requires a high-level config be set in the `--config-path` argument. E.g.

```
imsi ensemble --config-path=config.yaml
```

The entry config consists of two main sub-levels, the `ensemble_level` and `member_level`.

### `ensemble_level` parameters
These are parameters that need only be logically defined *once per ensemble run*. For example:

```yaml
ensemble_level:
  user: ${oc.env:USER} # required, this recommended example sets omegaconf interpolation to $USER
  run_directory: /output/path/to/ensemble/setup_dirs/ # optional, defaults to cwd
  config_table: table.csv # optional
  share_repo: true # optional, defaults to false
```

| Parameter       | Description                                      | Default Value       |
|-----------------|--------------------------------------------------|---------------------|
| user            | The user running the ensemble                    | `$USER`, can be overriden by user               |
| run_directory   | Directory where ensemble setup directories are created | Current working directory |
| config_table    | Path to the configuration table. See more on configuration tables below                  | `None`           |
| share_repo      | If True, the first ensemble member's setup `src` repository is symlinked to each subsequent directory's setup directory.               | `False`               |
| aliases      | `alias: parameter` pairs to help keep table headers short.               | `None`               |

### `member_level` parameters
These are parameters that are defined *once per ensemble member* and can represent any imsi compatible parameter. Any `member_level` variable can be either a value, or a list of values. If a list is specified, the ensemble tool will setup a new run for each unique value. 