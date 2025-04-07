To run tests, you can specify the `--target-repo` and `--target-branch` on which you would like to perform the `imsi` integration tests. The defaults are set as `--target-repo=git@gitlab.science.gc.ca:CanESM/CanESM5.git` and `--target-branch=imsi-integration`. To run with explicit parameters do e.g.:

```bash
coverage run -m pytest --target-repo=git@gitlab.science.gc.ca:rna001/CanESM5.git --target-branch=config_validation tests/
```