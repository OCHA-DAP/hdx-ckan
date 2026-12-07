# 001 — Mixpanel JQL: Query API endpoint with `project_id`

Jira: [HDX-11790](https://humanitarian.atlassian.net/browse/HDX-11790)

Server-side JQL calls (download / page-view stats) move to the Mixpanel Query API, send the
`project_id` and authenticate with a service account. The old project API secret is removed.

---

## Scope

Included:
- JQL URL `https://mixpanel.com/api/2.0/jql` → `https://mixpanel.com/api/query/jql`.
- `project_id` sent on every JQL request.
- Service account auth; `hdx.analytics.mixpanel.secret` removed.
- Startup check for the new config.

Out of scope: JQL scripts, transformers, caching, callers, client-side tracking
(`hdx.analytics.mixpanel.token`), EU endpoint, timeouts / retries.

---

## Current state

- `util/jql.py` — `JqlQueryExecutor._run_query()` posts the script to `/api/2.0/jql` with
  `auth=(hdx.analytics.mixpanel.secret, '')`. Every executor subclass goes through it.
- Errors are caught in `run_query()` and logged; callers get `{}`.
- Tests are short-circuited (`ckan.site_id == 'test.ckan.net'` → `{}`).
- `hdx.analytics.mixpanel.secret` is read only by `jql.py`.

---

## Target

```
POST https://mixpanel.com/api/query/jql?project_id=<project_id>
     auth = (<service account username>, <service account secret>)
     body = script=<JQL>

Startup (HDXThemePlugin.configure)
  ├─ ckan.site_id == test.ckan.net        → skip
  ├─ ckan.site_url host ends with .local  → skip
  └─ any of the 3 keys empty              → RuntimeError, app does not start
```

| Config key | Env var |
|---|---|
| `hdx.analytics.mixpanel.project_id` | `HDX_MIXPANEL_PROJECT_ID` |
| `hdx.analytics.mixpanel.service_account.username` | `HDX_MIXPANEL_SERVICE_ACCOUNT_USERNAME` |
| `hdx.analytics.mixpanel.service_account.secret` | `HDX_MIXPANEL_SERVICE_ACCOUNT_SECRET` |

---

## Changes

| File | Change |
|---|---|
| `ckanext-hdx_theme/.../util/jql.py` | New URL constant; `params={'project_id': …}`; service account `auth`; `CONFIG_API_SECRET` removed; new `validate_mixpanel_jql_config(config)` — error names the missing keys, never values |
| `ckanext-hdx_theme/.../plugin.py` | Implement `IConfigurable`; `configure()` calls the check |
| `ckanext-hdx_theme/.../config_declaration.yaml` | Add the 3 keys (no defaults); remove `hdx.analytics.mixpanel.secret` |
| `docker/prod.ini.tpl` | Add the 3 keys from env vars; remove the `secret` line |
| `common-config-ini.txt` | Remove the `secret` placeholder; add the 3 keys **commented out** (a non-empty placeholder would pass the check) |
| `docker-compose.devcontainer.yml` | Replace `HDX_MIXPANEL_SECRET` with the 3 env vars, empty (`.local` host, so allowed) |
| `docker-compose.yml` (CI) | The 3 env vars set to `ci-not-configured`, so the CI container still loads the app |
| `ckanext-hdx_theme/docs/analytics/index.rst` | Setup steps: the 3 keys replace the `secret` |
| `ckanext-hdx_theme/.../tests/test_analytics/test_jql_config.py` (new) | Check: test / `.local` skip, each missing key raises, all set passes. Request: mocked `requests.post` gets the new URL, `project_id`, service account auth |

---

## Decisions taken

| # | Question | Decision |
|---|---|---|
| D1 | Authentication | Mixpanel service account |
| D2 | How `project_id` is sent | Query-string parameter |
| D3 | Missing config | App fails at startup; all 3 keys enforced |
| D4 | Exempt environments | Local (`ckan.site_url` host ends with `.local`) and tests (`ckan.site_id == test.ckan.net`) |
| D5 | `hdx.analytics.mixpanel.secret` / `HDX_MIXPANEL_SECRET` | Removed in this task |
| D6 | Where the check runs | `HDXThemePlugin.configure` — web app, jobs worker and CLI |
| D7 | CI container (non-`.local` host) | Placeholder env values in `docker-compose.yml` |
| D8 | Region | US endpoint only |

---

## Rollout

1. Create the Mixpanel service account and get the project id.
2. Add the 3 env vars to every deployed environment; drop `HDX_MIXPANEL_SECRET`.
3. Deploy — an environment missing any of them won't start (by design).

---

## Verification

- [ ] `hdx_theme` tests pass, including `test_jql_config.py`.
- [ ] Devcontainer starts with the 3 env vars empty.
- [ ] Non-`.local` instance with a missing key refuses to start; error names the key only.
- [ ] Staging: dataset download sparkline and org stats show data; no Mixpanel errors in logs.
- [ ] CI: `ckan` container serves and all suites pass.
