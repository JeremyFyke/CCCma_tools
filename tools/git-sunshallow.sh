#!/bin/bash

# note: does NOT assume you are in the superrepo (so this command can work
# for individual submodules too)
git fetch --unshallow
git submodule foreach --recursive "git fetch --unshallow"
