SHELL ?= /bin/bash
TIMESTAMP ?= $(shell date +"%Y%m%d-%H%M")

MAKEFILE_PATH := $(abspath $(lastword $(MAKEFILE_LIST)))
MAKEFILE_DIR := $(dir $(MAKEFILE_PATH))
HOME_PATH ?= $(MAKEFILE_DIR)
ENV_NAME ?= _venv
ENV_PATH ?= $(abspath $(HOME_PATH)/$(ENV_NAME))

PYTHON_GLOBAL ?= python3
PIP = '$(ENV_PATH)/bin/pip'
PYTHON = '$(ENV_PATH)/bin/python' -u
UVICORN = '$(ENV_PATH)/bin/uvicorn'
PYTEST = '$(ENV_PATH)/bin/pytest'

DOCKER ?= DOCKER_BUILDKIT=1 BUILDKIT_PROGRESS=plain docker
CONNAME ?= mapas

DEPLOY_USER ?= mapas.tktk.in
DEPLOY_USER_KEY := ./_keys/key
DEPLOY_USER_KEY_PUB := ./_keys/key.pub
DEPLOY_HOST ?= mapas.tktk.in
DEPLOY_TARGET ?= $(DEPLOY_USER)@$(DEPLOY_HOST)
DEPLOY_PATH ?= /home/$(DEPLOY_USER)/

SSH ?= ssh
SCP ?= scp

.PHONY: help

help:
	-@grep -E "^[a-z_0-9]+:" "$(strip $(MAKEFILE_LIST))" | grep '##' | sed 's/:.*##\s*/ —— /ig'
	@echo ""
	@echo "local fun:"
	@echo " > make tea"
	@echo ""
	@echo "demo server deploy:"
	@echo " > make deploy_install_sudo DEPLOY_TARGET=root@mapas.tktk.in"
	@echo " > make container_build deploy_load_image deploy_create_container deploy_restart"
	@echo ""


tea: clean venv venv-dev build lint tests demodb start  ## build and start


venv:  ## install python runtime environment
	$(PYTHON_GLOBAL) -m venv "$(ENV_PATH)"
	$(PIP) install --upgrade --requirement '$(HOME_PATH)mapas/back/requirements.txt'

venv-dev: venv  ## install python dev environment
	$(PIP) install --upgrade --requirement '$(HOME_PATH)mapas/back/requirements-dev.txt'

start:  ## start local demo server ($MAPA_LISTEN_HOST:$MAPA_LISTEN_PORT, default 127.0.0.1:8000)
	cd mapas/back/; \
	MAPAS_SERVE_STATIC="$(HOME_PATH)/mapas/front/www/" \
	MAPAS_DATABASE_URL="$${MAPAS_DATABASE_URL:-sqlite:///$(HOME_PATH)/db.sqlite}" \
	$(PYTHON) ./main.py

build: venv build_front clean  ## build

build_front:
	cd '$(HOME_PATH)mapas/front/'; \
	make \
	--directory='$(HOME_PATH)mapas/front/' \
	--file='$(HOME_PATH)mapas/front/Makefile' \
	build_tools build

lint:  ## run backend linters
	'$(ENV_PATH)/bin/black' --check mapas/back/ mapas/tools/
	'$(ENV_PATH)/bin/ruff' check mapas/back/ mapas/tools/

autoformat:  ## run backend linters
	'$(ENV_PATH)/bin/black' mapas/back/ mapas/tools/

tests:  ## run backend tests
	cd mapas/back/; \
	$(PYTHON) -m unittest discover --verbose --failfast --catch --start-directory tests

tests-n: N ?= 25
tests-n:
	for n in $(shell seq 1 $(N)); do make tests || exit $$?; done

clean:  ## clear python cache
	-find '$(HOME_PATH)mapas/back/' -iname '*.pyc' -print -delete
	-find '$(HOME_PATH)mapas/back/' -iname __pycache__ -print -delete
	-find '$(HOME_PATH)mapas/back/' -ipath '*/\.pytest_cache/*' -print -delete

#
### databases
testdb:  ## create test database
	cd mapas/back/; \
	MAPAS_DATABASE_URL='sqlite:///$(HOME_PATH)/db.sqlite' \
	$(PYTHON) ../tools/demodb.py

demodb:  ## create demo database (cities)
	cp -v demodb.sqlite db.sqlite

citydb: GEONAMES_SOURCE ?= https://download.geonames.org/export/dump/cities15000.zip
citydb: GEONAMES_FILEZIP ?= "$(HOME_PATH)/_data/cities15000.zip"
citydb: GEONAMES_FILE ?= "$(HOME_PATH)/_data/cities15000.txt"
citydb: GEONAMES_COUNTRY_SOURCE ?= https://download.geonames.org/export/dump/countryInfo.txt
citydb: GEONAMES_COUNTRY_FILE ?= "$(HOME_PATH)/_data/countryInfo.txt"
citydb:  ## download (from geonames), parse and generate cities database
	@echo "Download files from geonames.org …"
	mkdir -pv `dirname "$(GEONAMES_FILEZIP)" "$(GEONAMES_COUNTRY_FILE)"`
	[ -f "$(GEONAMES_FILEZIP)" ] || wget "$(GEONAMES_SOURCE)" -O "$(GEONAMES_FILEZIP)"
	unzip -o "$(GEONAMES_FILEZIP)" -d `dirname "$(GEONAMES_FILE)"`
	[ -f "$(GEONAMES_COUNTRY_FILE)" ] || wget -c "$(GEONAMES_COUNTRY_SOURCE)" -O "$(GEONAMES_COUNTRY_FILE)"
	ls -l $(GEONAMES_COUNTRY_FILE) $(GEONAMES_FILE)
	cd mapas/back/; \
	PYTHONPATH="$(HOME_PATH)mapas/back/"  \
	MAPAS_DATABASE_URL='sqlite:///$(HOME_PATH)/db.sqlite' \
	$(PYTHON) "../tools/citydb.py" "$(GEONAMES_FILE)" "$(GEONAMES_COUNTRY_FILE)"


#
### containers
container_build:  ## build container
	$(DOCKER) build \
	--file mapas.Dockerfile \
	--tag "$(CONNAME)" \
	--force-rm \
	"$(HOME_PATH)"

container_run: container_stop  ## run container (local)
	$(DOCKER) run \
	--publish 8000:8000 \
	--tty --interactive \
	--rm \
	--name "$(CONNAME)" \
	"$(CONNAME)"

container_stop:  ## stop container (local)
	-"$(DOCKER)" stop -t 1 "$(CONNAME)"


#
### deploy to mapas.tktk.in
create_keys: HT_USER := $(shell openssl rand -hex 16)
create_keys: HT_PASSWD := $(shell openssl rand -hex 16)
create_keys:
	mkdir -pv ./_keys
	[ -f $(DEPLOY_USER_KEY) ] || ssh-keygen -t ed25519 -a 100 -f $(DEPLOY_USER_KEY) -C "$(DEPLOY_USER)"
	@ls -l $(DEPLOY_USER_KEY)

deploy_install_sudo: create_keys ## setup nginx proxy and systemd service (at deploy host)
	$(SSH) $(DEPLOY_TARGET) sudo "\
	useradd --user-group --groups www-data --shell /bin/rbash --create-home --home-dir $(DEPLOY_PATH) $(DEPLOY_USER); \
	loginctl enable-linger $(DEPLOY_USER); \
	chmod 711 $(DEPLOY_PATH); \
	mkdir -pv $(DEPLOY_PATH)/.ssh; \
	"
	-$(SCP) "$(DEPLOY_USER_KEY_PUB)" "$(DEPLOY_TARGET):$(DEPLOY_PATH)/.ssh/authorized_keys"
	$(SSH) $(DEPLOY_TARGET) sudo "\
	chown -R $(DEPLOY_USER):$(DEPLOY_USER) $(DEPLOY_PATH)/.ssh; \
	chmod 700 $(DEPLOY_PATH)/.ssh; \
	chmod 600 $(DEPLOY_PATH)/.ssh/authorized_keys; \
	ln -sfv $(DEPLOY_PATH)/deploy/nginx.conf /etc/nginx/sites-enabled/mapas.tktk.in.conf; \
	"

deploy_copy_files: clean ## copy files (to deploy host)
	$(SSH) $(DEPLOY_TARGET) 'mkdir -p "$(DEPLOY_PATH)" "$(DEPLOY_PATH)/logs"'
	-rsync --recursive --verbose \
	--exclude  "node_modules" \
	"$(HOME_PATH)/deploy" "$(HOME_PATH)/mapas" "$(HOME_PATH)/Makefile" \
	"$(DEPLOY_TARGET):$(DEPLOY_PATH)/"

deploy_install:
	$(SSH) $(DEPLOY_TARGET) "\
	systemctl link --user --force $(DEPLOY_PATH)/deploy/systemd-podman-mapas.service; \
	systemctl --user daemon-reload; \
	systemctl --user enable systemd-podman-mapas.service; \
	systemctl --user stop systemd-podman-mapas.service; sleep 2; \
	"

deploy_restart:
	$(SSH) $(DEPLOY_TARGET) "\
	systemctl --user restart systemd-podman-mapas.service; \
	sg www-data -c 'sudo systemctl reload nginx'; \
	"

deploy_load_image: container_build ## load container (at deploy host)
	$(DOCKER) save "$(CONNAME)" | $(SSH) $(DEPLOY_TARGET) $(DOCKER) load

deploy_create_container: deploy_stop_container ## create container from loaded/pulled image (at deploy host)
	$(SSH) $(DEPLOY_TARGET) '$(DOCKER) create \
	--name "$(CONNAME)" \
	--replace=true \
	--restart=on-failure:10 \
	--network=slirp4netns \
	--publish 127.0.0.1:8090:8000 \
	"$(CONNAME)"'

deploy_stop_container:
	-@$(SSH) $(DEPLOY_TARGET) '$(DOCKER) container stop -t 1 $(CONNAME); $(DOCKER) container rm $(CONNAME)'
