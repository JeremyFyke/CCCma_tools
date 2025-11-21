#!/bin/bash

# note: does NOT assume you are in the superrepo (so this command can work
# for individual submodules too)

# restore tracking branches first
# (for checkout after unshallowing; --single-branch is retained even after unshallow)
git remote set-branches origin '*'
git submodule foreach --recursive "git remote set-branches origin '*'"

git fetch --unshallow
git submodule foreach --recursive "git fetch --unshallow"
