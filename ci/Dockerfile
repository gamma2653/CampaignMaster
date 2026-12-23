# What the Linux test jobs in ci.json run in: the Pythons, Poetry, a virtual display, the libraries Qt needs, and
# Node for the test that builds the whole app.
FROM python:3.12
COPY --from=node:20 /usr/local/bin/node /usr/local/bin/
COPY --from=node:20 /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
RUN apt-get update && apt-get install -y --no-install-recommends \
      xvfb xauth libegl1 libgl1 libdbus-1-3 libfontconfig1 libxkbcommon0 libxkbcommon-x11-0 libxcb-cursor0 \
      libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0 libxcb-randr0 libxcb-render-util0 libxcb-image0 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv "poetry>=2,<3" && uv python install 3.12 3.13
