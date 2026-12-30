# Local development setup

This repository is HDX's customized CKAN installation. It contains CKAN core
under `ckan/`, HDX extensions in the `ckanext-*` directories, and the HDX theme
in `ckanext-hdx_theme`. The recommended way to run it locally is the VS Code
dev container. The root `docker-compose.yml` stack is mainly used to run tests.

> **Verification note**
>
> Every command below is taken from a file in this repository (Dockerfiles,
> Compose files, `setup_py_helper.sh`, `docker/ckan_helper.sh`, the
> `.devcontainer` scripts, or `TESTING.md`). The full setup was not run while
> writing this guide. Steps that restore HDX data require internal Jenkins or
> AWS credentials and are marked **Internal**; external contributors can start
> with an empty database instead.

## What runs locally

| Component | How this repository provides it |
| --- | --- |
| CKAN application | `Dockerfile`, based on `unit:python3.11-slim`, with code in `/srv/ckan` |
| Configuration | `docker/prod.ini.tpl` rendered to `/etc/ckan/prod.ini` by `docker/ckan_helper.sh`; shared settings in `common-config-ini.txt` |
| PostgreSQL/PostGIS | `postgis/postgis:11-3.2-alpine` in `docker-compose.devcontainer.yml`; `docker/postgres/init/20_hdxdbinit.sh` creates the `ckan`, `datastore` and `gis` roles and databases on first start |
| Solr | `solr:8.11.2-slim` with ZooKeeper; the HDX schema comes from `ckanext-hdx_search/ckanext/hdx_search/` |
| Redis-compatible cache | `valkey/valkey:alpine` |
| Python extensions | `requirements.txt` for CKAN and third-party extensions, plus `setup_py_helper.sh` for the local `ckanext-*` packages |
| Theme | `ckanext-hdx_theme`, installed as an editable package and enabled as the `hdx_theme` plugin |

The test stack in `docker-compose.yml` is smaller: Solr 9.9, PostgreSQL 16, Valkey,
the CKAN image built from `Dockerfile`, and the HXL proxy. It does not mount the
dev container's database initialization scripts.

## Prerequisites

- Docker and Docker Compose.
- For the recommended path: VS Code with the **Dev Containers** extension.
- A copy of the local secrets file:

  ```bash
  cp .devcontainer/.env.secrets.template .devcontainer/.env.secrets
  ```

  Fill in the values you have. `.env.secrets` is gitignored. The dev container
  loads this file through `.devcontainer/docker-compose.yml`.
- The dev container Compose file joins an external Docker network named
  `proxy`. Create it once if it does not exist:

  ```bash
  docker network create proxy
  ```

  The test guide notes that running the test stack needs roughly 4 GB of RAM.

## Option A: VS Code dev container

This is the path described by `.devcontainer/README.md`.

1. Clone this repository and open the folder in VS Code.
2. Select **Reopen in Container** when prompted, or run **Dev Containers:
   Reopen in Container** from the command palette.
3. Wait for the container to build. `.devcontainer/devcontainer.json` uses
   `docker-compose.devcontainer.yml` plus `.devcontainer/docker-compose.yml`,
   starts the `ckan` service, and mounts the repository at `/srv/ckan`.

The image is built from `.devcontainer/Dockerfile.devcontainer`, which extends
`public.ecr.aws/unocha/hdx-ckan:dev`. The base image installs the pinned Python
dependencies with `pip-sync` and then runs `./setup_py_helper.sh`. That helper
installs CKAN itself and these local extensions in editable mode:

```text
hdx_service_checker ytp-request hdx_hxl_preview hdx_dataviz hdx_pages
hdx_theme hdx_package hdx_search hdx_org_group hdx_users hdx_user_extra
hdx_office_preview hdx_smtp_assumerole
```

The dev container's `postCreateCommand` runs `setup_py_helper.sh` and installs
the remaining requirements. `docker/ckan_helper.sh` creates `/etc/ckan/prod.ini`
from `docker/prod.ini.tpl` and `/etc/ckan/less.ini`, and prepares the filestore,
webassets and log directories.

### Known dev container issue (untested workaround)

The `postCreateCommand` in `.devcontainer/devcontainer.json` references
`requirement-setuptools.txt` and `docker/hdxckantool-ng.py`, but neither file is
in this repository. The first missing file stops the command chain.

If the post-create step stops there, run the remaining setup commands from
`/srv/ckan`:

```bash
pip install --upgrade -r requirements.txt
pip install -r requirements-hdxckantool.txt
sh ./docker/ckan_helper.sh
pip install -r dev-requirements.txt
```

The `hdxckantool` command itself is installed by the base image, so the final
symlink to the missing `hdxckantool-ng.py` is not needed for the commands in this
guide.

## Database and search setup

The dev container creates the PostgreSQL roles and databases automatically when
the `db` container initializes. There are two ways to fill them.

### Start with an empty local site

These commands follow the pattern in `.devcontainer/setup.sh`:

```bash
ckan -c /etc/ckan/prod.ini db init
ckan -c /etc/ckan/prod.ini user add ckan_admin email=admin@example.com password=test1234
ckan -c /etc/ckan/prod.ini sysadmin add ckan_admin
```

The credentials above are for a local container only.

Create the Solr collection and build the search index:

```bash
hdxckantool solr add -s hdx-solr -c ckan -f
hdxckantool solr reindex --clear --fast
```

### Restore an HDX database and files (Internal)

With access to the HDX build server and development filestore, the all-in-one
command is:

```bash
hdxckantool magic
```

It pulls the latest database and file backups, restores the databases, syncs the
S3 filestore, recreates the Solr collection and reindexes it.

For the individual steps, use the commands documented in
`.devcontainer/README.md`:

```bash
hdxckantool db pgpass
hdxckantool db schema
hdxckantool db pull -a
hdxckantool -v db restore -f /srv/backup/ckan.pg_restore -d ckan -c
hdxckantool -v db restore -f /srv/backup/datastore.pg_restore -d datastore -c
hdxckantool files pull
hdxckantool files restore
hdxckantool solr add -s hdx-solr -c ckan -f
hdxckantool solr reindex --clear --fast
hdxckantool filestore sync -c
```

`db pull` and `files pull` prompt for a Jenkins username and password. The
reindex can take a long time on a full HDX database.

## Run CKAN

Inside the dev container, start the development server with:

```bash
ckan -c /etc/ckan/less.ini run -H 0.0.0.0
```

That is the same config and host used by the **Debug CKAN - no reload** launch
configuration in `.vscode/launch.json`, so **Run and Debug → Debug CKAN** also
works. CKAN listens on port 5000. The dev container Compose file also labels the
service for a local Caddy proxy at `data.humdata.local`.

CKAN's compiled webassets are stored in `/srv/webassets`. To rebuild them:

```bash
hdxckantool webassets
```

This runs `ckan -c <config> asset build` and fixes permissions on
`/srv/webassets`. The production container runs the same command from
`docker/run_unit` before starting NGINX Unit.

## Extensions

Python dependencies are pinned in `requirements.txt`, compiled from
`requirements.in`. Besides CKAN itself, this installs extensions such as
`ckanext-dcat`, `ckanext-requestdata`, `ckanext-showcase`,
`ckanext-s3filestore`, `ckanext-security`, `datapusher-plus` and
`ckanext-sitemap`.

The local HDX extensions are installed editable by `setup_py_helper.sh`. Their
plugin names are enabled in the `ckan.plugins` setting in
`common-config-ini.txt`; the test configuration in
`docker/hdx-test-core.ini.tpl` has a separate `ckan.plugins` list.

To add another extension, follow its own installation instructions, install it
into the same Python environment, and add its plugin name to `ckan.plugins`.
`ckanext-hdx_package`, `ckanext-hdx_search`, `ckanext-hdx_theme` and the other
`ckanext-hdx_*` directories are examples of extensions maintained in this
repository.

## Theme setup

`ckanext-hdx_theme` contains the HDX templates, static assets and styles:

- Jinja templates: `ckanext-hdx_theme/ckanext/hdx_theme/templates`
- JavaScript and CSS assets: `ckanext-hdx_theme/ckanext/hdx_theme/fanstatic`
- LESS sources: `ckanext-hdx_theme/ckanext/hdx_theme/less`
- V2 components and styles: `ckanext-hdx_theme/ckanext/hdx_theme/fanstatic/v2`

The extension is installed by `setup_py_helper.sh` and enabled through
`ckan.plugins`. After changing assets, run `hdxckantool webassets` as shown
above.

For V2 styles, the IDE compiles `.less` files to CSS on save. Do not run
`lessc`, `gulp`, `npm run build`, or another LESS compilation command for those
files; edit the `.less` source and let the IDE update the CSS in
`fanstatic/v2/`. The root `package.json` and `gulpfile.js` are for CKAN's own
vendor libraries and base styles, not for compiling the HDX V2 theme.

## Run tests

The quick path is `run-plugin-tests.sh`, which starts the root Compose stack if
needed and runs one plugin's tests:

```bash
./run-plugin-tests.sh hdx_theme
```

Initialize the stack without running tests:

```bash
./run-plugin-tests.sh --init-only
```

`TESTING.md` documents the full test workflow, manual Compose initialization,
coverage commands and troubleshooting. The script creates the Solr collection,
generates `hdx-test-core.ini` from `docker/hdx-test-core.ini.tpl`, creates the
`datastore` database and role, and builds the test search index before running
pytest with `hdx-test-core.ini`.

## Useful files

| File | Purpose |
| --- | --- |
| `.devcontainer/README.md` | Dev container workflow and HDX data restore commands |
| `.devcontainer/devcontainer.json` | Compose files, workspace folder and post-create command |
| `docker-compose.devcontainer.yml` | CKAN, PostGIS, Valkey, Solr and ZooKeeper services for development |
| `docker-compose.yml` | Test/CI stack |
| `Dockerfile` | CKAN image and Python dependency installation |
| `setup_py_helper.sh` | Editable installs of CKAN and the local HDX extensions |
| `docker/ckan_helper.sh` | Config generation and directory/permission setup |
| `docker/prod.ini.tpl` | Environment-driven CKAN configuration template |
| `common-config-ini.txt` | Shared CKAN and HDX settings, including `ckan.plugins` |
| `TESTING.md` | Test stack usage and troubleshooting |

## Troubleshooting

- If a file edited on the host looks stale inside the container, remember that
  editors and `git checkout` can replace a file instead of writing it in place.
  Rewrite the file in place and compare checksums on the host and in the
  container.
- Check for port conflicts on 5000 (CKAN), 5432 (PostgreSQL) and 8983 (Solr).
  The dev container publishes PostgreSQL on host port 25432 and Solr on 8983.
- For the test stack, `docker compose ps` shows service state and
  `docker compose logs ckan` shows application logs.
- Stop the test stack with `docker compose down`. Use `docker compose down -v`
  only when you also want to delete its database and Solr volumes.
