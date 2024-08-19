# imsi-cli

This is a wrapper for the main `cli` of `imsi`.

It is responsible for the following things:
1. Creating a temporary clone of a repository that supports imsi, and to launch the setup functions
contained in the imsi-src.
2. Defines the on-disk version of imsi to be used
3. Calling the `imsi` cli functions via the uim after defining the on-disk imsi version

### Installation

From within the `imsi-cli` repo
```python
pip install . 
```

### Technical notes
This code has upstream dependencies on the imsi-src code, so when those are updated, the CLI will also need to be updated.