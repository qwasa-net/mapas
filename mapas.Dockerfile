FROM python:3.13-slim

# get build tools, create user
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    make libsqlite3-0 sqlite3 && \
    apt-get clean && rm -rf /var/lib/apt/lists/* && \
    groupadd mapas && \
    useradd --gid mapas --home-dir /mapas --create-home --shell /bin/false mapas

# app settings
EXPOSE 8000
USER mapas
WORKDIR /mapas/

# copy src
COPY --chown=mapas:mapas ./Makefile ./demodb.sqlite /mapas/
COPY --chown=mapas:mapas ./mapas /mapas/mapas

# build app
RUN cd /mapas/; chmod 775 -R /mapas/; ls -lh; make venv clean

ENV MAPAS_DATABASE_URL='sqlite:////mapas/demodb.sqlite'
ENV MAPAS_LISTEN_HOST='0.0.0.0'
ENV MAPAS_LISTEN_PORT='8000'
ENV MAPAS_API_PREFIX='/api'
ENV MAPAS_DEBUG='false'

# start
CMD ["/usr/bin/make", "--makefile=/mapas/Makefile", "--directory=/mapas", "start"]
