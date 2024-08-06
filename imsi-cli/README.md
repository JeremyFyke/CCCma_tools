# imsi-cli

This is a wrapper for the main `cli` of `imsi`.

It is responsible for the following things:
1. Perform basic setup commands, directory creationg, git cloning, creationg of runid etc
2. Defining the on-disk version of imsi to be used
3. Calling the `imsi` cli functions after defining the on-disk imsi version
 
### Installation

From within the `imsi-cli` repo
```python
pip install . 
```

### Technical notes
This code only really has two requirements, `Click` and `GitPython`. The TWG will need to install this tool into a group-accessible environment.