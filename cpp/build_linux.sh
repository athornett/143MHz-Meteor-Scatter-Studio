#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - build libmeteor_core.so (Linux) or libmeteor_core.dylib (macOS).
cd "$(dirname "$0")" || exit 1
EXT=so; [ "$(uname)" = Darwin ] && EXT=dylib
${CXX:-c++} -O2 -ffast-math -std=c++17 -shared -fPIC -pthread meteor_core.cpp -o libmeteor_core.$EXT || exit 1
mkdir -p ../native && cp libmeteor_core.$EXT ../native/ && echo "Built libmeteor_core.$EXT"
