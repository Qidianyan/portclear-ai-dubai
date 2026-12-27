#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 showcase/prepare.py
./node_modules/.bin/tsc -p showcase
./node_modules/.bin/vite build showcase --base=./ --target es2022
touch showcase/dist/.nojekyll
python3 showcase/runtime.py
