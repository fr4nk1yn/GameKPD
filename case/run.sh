#!/bin/sh
# Runs a v3 script with the dependencies it needs (uv fetches them; Python 3.13 has prebuilt wheels).
#   ./run.sh keypad_v3.py      ./run.sh print/prepare_print.py      ./run.sh keycaps/keycaps.py
exec uv run --no-project --python 3.13 --with manifold3d --with triangle --with shapely --with numpy \
    --with scipy --with matplotlib --with fonttools python "$@"
