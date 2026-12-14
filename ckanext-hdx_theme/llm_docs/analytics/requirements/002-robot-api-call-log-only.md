# 002 — "robot api call": log instead of sending to Mixpanel

Jira: [HDX-11798](https://humanitarian.atlassian.net/browse/HDX-11798)

The server-side `robot api call` event is temporarily not sent to Mixpanel. It is written to the
application log instead, with its properties as separate JSON fields. Other analytics events are
not affected.

---

## Solution

```
API request (/api/action/...)
  └─ existing checks (hdx.analytics.track_api, /action/ path, excluded UAs) → unchanged
  └─ SEND_API_CALLS_TO_MIXPANEL = True   → _send_to_queue (Mixpanel)
  └─ SEND_API_CALLS_TO_MIXPANEL = False  → _log_event → log.info, nothing sent   ← current
```

- `SEND_API_CALLS_TO_MIXPANEL` is a module constant in `util/analytics_api.py`; set it to `True`
  to send to Mixpanel again.
- `APICallAnalyticsSender.log_event()` builds the event as for a real send, then logs the message
  `robot api call` with the properties passed as `extra=`. Errors are caught and logged, so the API
  request is never affected.
- `ckan.json.log` uses `pythonjsonlogger.jsonlogger.JsonFormatter`, so each property is a separate
  JSON field; the plain-text logs show only the message.
- Field names: `LOG_FIELD_PREFIX` (`analytics_`) + the Mixpanel property name, `$` stripped and
  spaces turned into `_`:

| Mixpanel property | Log field |
|---|---|
| event name | `analytics_event_name` |
| distinct id (`mixpanel_tracking_id`) | `analytics_distinct_id` |
| `action name`, `event source` | `analytics_action_name`, `analytics_event_source` |
| `user agent`, `ip`, `referer url` | `analytics_user_agent`, `analytics_ip`, `analytics_referer_url` |
| `$os`, `$browser`, `$browser_version`, `$current_url` | `analytics_os`, `analytics_browser`, `analytics_browser_version`, `analytics_current_url` |
| `time`, `server side` | `analytics_time`, `analytics_server_side` |

- Not logged: `mixpanel_token`, `ga_meta`.
- The lines are logged at `INFO` through the `ckanext` logger (`${HDX_LOG_LEVEL}`, Dockerfile
  default `INFO`); an environment set above `INFO` won't show them.

---

## Files affected

| File | Change |
|---|---|
| `ckanext-hdx_theme/.../util/analytics_api.py` | `SEND_API_CALLS_TO_MIXPANEL` (False) and `LOG_FIELD_PREFIX` constants; `send_api_analytics()` branches to `_send_to_queue` or `_log_event`; new `APICallAnalyticsSender.log_event()` / `_get_log_fields()` |
| `ckanext-hdx_theme/.../tests/test_analytics/test_robot_api_call.py` | Send tests patch the constant to True; new tests: event logged (fields, prefix, no token) and not sent when disabled; excluded browser neither sent nor logged |

---

## Decisions taken

| # | Question | Decision |
|---|---|---|
| D1 | How sending is switched off | Hard-coded module constant, easy to flip back |
| D2 | Log level and content | `INFO`; all event properties incl. action name, user agent and IP; no token |
| D3 | Log format | Properties passed as `extra=`, so they are separate JSON fields in the JSON log |
| D4 | Shape of the JSON fields | Flat, prefixed with `analytics_`, snake_case, for easy Kibana queries |

---

## Verification

- [x] `hdx_theme` tests pass, including `test_robot_api_call.py`.
- [ ] Staging: an API call (non-browser UA) produces a `robot api call` line in `ckan.json.log`
      with the `analytics_*` fields; the fields are searchable in Kibana; no new events in Mixpanel.
