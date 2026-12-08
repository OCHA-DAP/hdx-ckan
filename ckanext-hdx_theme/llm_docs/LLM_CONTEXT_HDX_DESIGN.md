# HDX design context (templates, CSS, JS)

Purpose: This file gives LLMs a quick map of how HDX (CKAN-based) pages are structured and where the current HTML, CSS, and JS live, so future tasks can recreate or refactor existing designs safely.

---

## ⚠️ Mandatory Rules for V2 Work

These rules apply to every task that touches the V2 redesign. Violating them introduces regressions or duplicate code.

### 1 — Never compile LESS files

The IDE compiles LESS to CSS automatically whenever a `.less` file is saved. **Do not run `lessc`, `gulp`, `npm run build`, or any other LESS compilation command.** Just edit the source `.less` file and the compiled `.css` output in `fanstatic/v2/` will update on its own.

If a `.css` output appears out of date, that is an environment issue for the developer to resolve — do not attempt to fix it by running compilation tools.

### 2 — Always reuse existing V2 components

Before writing any new HTML, CSS, or JS for a V2 feature, check whether an existing component already covers the requirement.

**Component parameters are documented in the snippet's header comment.** Read those before using a component.

**Do not duplicate links, routes, or section content** that is already rendered by an existing snippet. If you need the same content in a second context (e.g. a mobile panel reusing desktop menu sections), extract a shared body snippet and include it in both places.

### 3 — Always update STATUS.md when task state changes

Whenever a task is created, moved to `in_progress`, or `implemented`, update the status table in [`redesign/requirements/STATUS.md`](redesign/requirements/STATUS.md). Status must always reflect the current state.

---

## Design V2 Migration

HDX is undergoing a progressive redesign using a Figma-driven, responsive component system. For progress, architecture, and implementation status, see [**redesign/PROGRESS.md**](redesign/PROGRESS.md).

### Figma extraction process

Export components from Figma using **Locofy Lightning** with `Units: rem`, `Styling: CSS`, `File naming: Pascal Case`, `CSS Variables: ON`. Merge the plugin output (HTML + `global.css` + `index.css`) into a single reference HTML file (`global.css` content first, then `index.css`, all inside one `<style>` block). Use that merged file as input with the prompt in [**redesign/COMPONENT_IMPLEMENTATION_PROMPT.md**](redesign/COMPONENT_IMPLEMENTATION_PROMPT.md).

---

## Template roots and overrides

- Core CKAN templates: `ckan/templates/`
- HDX theme templates (overrides + new pages): `ckanext-hdx_theme/ckanext/hdx_theme/templates/`
- BEM component templates (legacy): `ckanext-hdx_theme/ckanext/hdx_theme/templates/bem.blocks/`
- V2 component templates: `ckanext-hdx_theme/ckanext/hdx_theme/templates/v2/components/`
- V2 component styles: `ckanext-hdx_theme/ckanext/hdx_theme/less/v2/components/`
- Compiled V2 CSS: `ckanext-hdx_theme/ckanext/hdx_theme/fanstatic/v2/components/`

HDX overrides CKAN by adding its template directories in `ckanext-hdx_theme/ckanext/hdx_theme/plugin.py` via `toolkit.add_template_directory(...)`. When a template name matches a core CKAN template, the HDX one takes precedence.

## Core layout templates (HDX theme)

There are three active layout base templates. The goal is to maintain exactly these three variants during the migration period, then converge to `v2/page.html` alone.

- `ckanext-hdx_theme/ckanext/hdx_theme/templates/base.html`
  - Base HTML skeleton for all pages.
  - Renders global analytics snippets and includes `{{ h.render_assets('style') }}`.
  - Sets the main `page` block where layout templates plug content.
- `ckanext-hdx_theme/ckanext/hdx_theme/templates/page.html`
  - Main full layout. Extends `base.html`.
  - Loads asset bundles: `hdx_theme/page-styles`, `hdx_theme/page-scripts`, `hdx_theme/search-scripts`, and onboarding bundles.
  - Assembles header, toolbar, flash messages, two-column layout, and footer.
- `ckanext-hdx_theme/ckanext/hdx_theme/templates/page_light.html`
  - "Light" layout variant for simplified pages.
  - Loads `hdx_theme/page-light-styles` and `hdx_theme/page-light-scripts`.
- `ckanext-hdx_theme/ckanext/hdx_theme/templates/v2/page.html`
  - New v2 layout. Extends `base.html` directly.
  - Loads Google Fonts and `hdx_theme/v2-page-styles`; legacy onboarding and `page-scripts` bundles commented out.
  - `{% block toolbar %}` renders the breadcrumb row; pages override only `{% block breadcrumb_items %}` inside it. Set `breadcrumb_row_class` to add modifier classes on the row div (e.g. `'hdx-v2-breadcrumb-row--white'` for white background, no bottom border).
  - Flash messages render as `c-alert` (`alert.html`, `extra_classes='hdx-v2-flash'`, category→variant).
  - Includes `v2/header.html` and `v2/footer.html` via `{% snippet %}`, passing `quick_links` fetched once at the top (pages without those menus set it to `[]`).
  - Target base for all pages once the v2 redesign is complete.

## Header and footer composition (HDX theme)

### Legacy header/footer (used by `page.html` and `page_light.html`)

- Header templates:
  - `ckanext-hdx_theme/ckanext/hdx_theme/templates/header_base.html`
  - `ckanext-hdx_theme/ckanext/hdx_theme/templates/header-global.html`
  - `ckanext-hdx_theme/ckanext/hdx_theme/templates/header-mobile.html`
- Footer templates:
  - `ckanext-hdx_theme/ckanext/hdx_theme/templates/footer.html`
  - `ckanext-hdx_theme/ckanext/hdx_theme/templates/footer-wide.html`

### V2 header/footer (used by `v2/page.html`)

- `ckanext-hdx_theme/ckanext/hdx_theme/templates/v2/header.html` — top-bar + responsive navbar (fully implemented)
- `ckanext-hdx_theme/ckanext/hdx_theme/templates/v2/footer.html` — dark-teal footer panel (fully implemented)

See [**redesign/PROGRESS.md**](redesign/PROGRESS.md) for the migrated-pages list.

## BEM components (HDX custom UI blocks)

HDX uses Block-Element-Modifier (BEM) components as reusable UI building blocks, layered on Bootstrap defaults.

- BEM LESS sources: `ckanext-hdx_theme/ckanext/hdx_theme/less/bem.blocks/`
  - Examples: `card.less`, `input_field.less`, `checkbox_field.less`, `select2_field.less`, `textarea_field.less`.
- BEM HTML snippets: `ckanext-hdx_theme/ckanext/hdx_theme/templates/bem.blocks/`
  - Examples: `card.html`, `input_field.html`, `checkbox_field.html`, `select2_field.html`, `textarea_field.html`.

When building or refactoring UI, prefer these BEM blocks and keep naming consistent.

## Static asset roots

- HDX theme public assets: `ckanext-hdx_theme/ckanext/hdx_theme/public/`
  - Images, fonts, site icons.
- HDX fanstatic assets (bundled by webassets): `ckanext-hdx_theme/ckanext/hdx_theme/fanstatic/`
  - Main CSS and JS sources referenced by the HDX webassets bundles.
- CKAN core public assets: `ckan/public/base/`
  - Core JS, vendor JS, images, and base styles.

## Webassets (CSS/JS bundling)

HDX and CKAN both use webassets. Bundles are referenced in templates via `{% asset 'bundle-name' %}` and compiled/served by CKAN.

### HDX theme bundles

- Bundle definitions: `ckanext-hdx_theme/ckanext/hdx_theme/fanstatic/webassets.yml`
- Common bundles used in layout templates:
  - `hdx_theme/page-styles`, `hdx_theme/page-scripts`
  - `hdx_theme/page-light-styles`, `hdx_theme/page-light-scripts`
  - `hdx_theme/bem-blocks-styles`, `hdx_theme/bem-blocks-scripts`
  - `hdx_theme/search-scripts`, `hdx_theme/search-styles`
- Bundles reference files from `ckanext-hdx_theme/ckanext/hdx_theme/fanstatic/` and also from CKAN core paths (for select2, etc.).

### CKAN core bundles

- Core JS bundles: `ckan/public/base/javascript/webassets.yml`
  - Main bundles include `main` and `ckan`.
- Core vendor bundles: `ckan/public/base/vendor/webassets.yml`
  - Vendor bundles include `jquery`, `vendor`, `bootstrap`, `select2-css`, etc.

## How assets are loaded in templates

- `base.html` uses `{{ h.render_assets('style') }}` and expects pages to contribute styles via `{% asset %}` blocks.
- `page.html` loads `hdx_theme/page-styles` and `hdx_theme/page-scripts` plus search and onboarding bundles.
- `page_light.html` loads `hdx_theme/page-light-styles` and `hdx_theme/page-light-scripts` plus onboarding bundles.

Example page-specific template (light search):
- `ckanext-hdx_theme/ckanext/hdx_theme/templates/light/search/search.html`
  - Adds `dataset-search-styles`, `dataset-styles`, `search-light-styles`, and corresponding scripts.

## Practical guidance for design changes

- Start from the layout template (`page.html`, `page_light.html`, or `v2/page.html`) and identify the specific page template that extends it.
- Check which asset bundles are loaded in that page and trace them back in `ckanext-hdx_theme/ckanext/hdx_theme/fanstatic/webassets.yml`.
- For UI elements (forms, cards, tables), inspect or reuse BEM blocks in `templates/bem.blocks` and styles in `less/bem.blocks`.
- Use CKAN core templates and assets as a baseline; HDX overrides live under the HDX theme path.

## Key pages

### Homepage (`/`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/home/index.html`
  - Extends `v2/page.html`. Adds `hdx_theme/v2-home-page-styles` (hero, intro, highlights, bar-chart) and `hdx_theme/v2-home-page-scripts` (Hammer.js, highlights-carousel.js, bar-chart.js). Overrides `content` (no breadcrumb row), so it outputs `{{ self.flash() }}` itself, first, above the hero band.

---

### Dataset list page (`/dataset` or `/search`)

#### V2 version (active)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/search/search.html`
  - Extends `v2/page.html`. Uses `v2=true` gate to switch UI inside shared snippets.
  - Two-column layout: `hdx-v2-search-sidebar` (filter panel) + `hdx-v2-search-content` (results).
  - Sysadmins: `generic_search` sets `SearchLogic(sysadmin_filters=True)`, which defaults to public datasets (Private is a QA filter); `v2/search-filters.html` adds a "Sysadmin filters" block (QA filters + Methodology checklists) after Advanced filters.
- **Core assets**: `hdx_theme/v2-search-page-styles`, `hdx_theme/v2-search-page-scripts` (highlight.js + search-page.js). MiniSearch/feature-index libs auto-loaded via `v2-search-scripts` (preloaded by `v2-page-scripts`).

#### Legacy desktop version

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/package/search.html`
  - Extends `page.html`. Uses Bootstrap two-column layout.
- **Core assets**: `hdx_theme/dataset-styles`, `hdx_theme/dataset-search-styles`; inherits `page.html` stack.

#### Legacy light version

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/light/search/search.html`
  - Extends `page_light.html`. No sidebar.
- **Core assets**: `hdx_theme/search-light-styles`, `hdx_theme/dataset-styles`, `hdx_theme/dataset-search-scripts`, `hdx_theme/dataset-scripts`.

---

### Dataset page (`/dataset/<name>`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/package/hdx_read.html`
  - Extends `v2/page.html`.
  - Includes `notification_platform/modals.html` (renders subscribe/unsubscribe drawers) and `notification_platform/buttons.html` (via `page-header.html`).
  - Includes `v2/data-use-survey-drawer.html` when the organisation has a `user_survey_url`: a resource card Download click opens the "HDX Data Use Survey" drawer (intro + "Not now" / "Take the survey"; the latter loads the survey iframe) until the survey is completed; while pending it takes precedence over the download-triggered notifications drawer.
  - QA: an "Under review" header label for everyone when a resource is under review. Sysadmins (not on HDX Connect or deleted datasets) also get the "Put all resources under review" / "Make all resources public" header action with a confirmation `c-drawer`, and a per-resource "QA actions" `c-dropdown--link` in the resource card's `caller()` slot; both call `hdx_mark_resource_in_quarantine`.
- **Core assets**: `hdx_theme/v2-dataset-page-styles`, `hdx_theme/v2-dataset-page-scripts` (section accordion + QA actions + `v2/data-use-survey-drawer.js`).

---

### Resource page (`/dataset/<name>/resource/<id>`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/package/resource_read.html`
  - Extends `v2/page.html`.
- **Core assets**: `hdx_theme/v2-resource-page-styles`, `hdx_theme/v2-resource-page-scripts` (Data
  dictionary AJAX load; loaded only when `res.datastore_active`).

---

### All Locations page (`/group`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/light/group/index.html`
  - Extends `v2/page.html`. Single-column layout.
- **Core assets**: `hdx_theme/v2-locations-list-page-styles`, `hdx_theme/v2-locations-list-page-scripts` (HRP filter + A-Z/Z-A sort toggle).

---

### All Organisations page (`/organization`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/organization/index.html`
  - Extends `v2/page.html`. Single-column layout (`content_class = 'hdx-v2-content-columns__content'`).
- **Core assets**: `hdx_theme/v2-org-list-page-styles`, `hdx_theme/v2-org-list-page-scripts` (`url-nav.js` + `org-list-page.js`).

---

### My Organisations dashboard (`/user/organizations/<id>`, own page only)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/user/read_organizations.html`
  - Extends `v2/user-dashboard-base.html` (menu from `h.hdx_get_user_dashboard_nav_sections()`, `<title>`, profile header), which extends the shared shell `v2/dashboard-base.html` (layout, left menu at XL, breadcrumb), which extends `v2/page.html`. Children set `nav_active` and `page_label`.
- **Core assets**: `hdx_theme/v2-search-page-styles` (sidebar/content layout classes), `hdx_theme/v2-dashboard-page-styles` (left menu, empty state), `hdx_theme/v2-user-dashboard-page-styles`.

---

### My Datasets dashboard (`/user/<id>`, any user)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/user/read.html`
  - Extends `v2/user-dashboard-base.html`; the search-page filters (plus an Update status dropdown) fill `{% block tertiary_content %}`, the right-hand column.
  - Another user's page: the base's `user_profile_header` block (`c-page-header` + `avatar`) and the public search cards.
  - List: `search_results_wrapper.html` with `admin_view=is_myself`, `title_size='dashboard'` and `list_subtitle`; cards via `package_item_v2.html`'s `admin_view` branch.
- **Core assets**: as My Organisations, plus `hdx_theme/v2-search-page-scripts`.

---

### HDX Connect Requests dashboard (`/user/my_requested_data/<username>`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/requestdata/my_requested_data.html` (HDX core override; the `ckanext-requestdata` view is unchanged)
  - Extends `v2/user-dashboard-base.html`; sets `user_dict` from `g.userobj`. Body: `v2/hdx-connect-sections.html` (title and New / Open / Archived headings via `v2/list-header.html`).
  - Request markup: `v2/hdx-connect-request.html` (request dict → `c-request-item` + actions), cards `c-request-card`, Archived grid `c-request-archive`; Reply / Decline drawers in `v2/hdx-connect-drawers.html`.
- **Core assets**: as My Organisations, plus `hdx_theme/v2-hdx-connect-page-styles` / `-scripts` (`url-nav.js` + `hdx-connect.js`).

---

### My Activity Stream dashboard (`/user/activity/<id>`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/user/activity_stream.html` (HDX override of the core activity plugin's template; the `activity.user_activity` view is unchanged)
  - Extends `v2/user-dashboard-base.html` for every user's stream; other users' streams get the profile header, "Activity Stream" labels and a Home / All Users / {name} / Activity Stream breadcrumb.
  - Timeline: `v2/activity-stream.html` with `object_type='user'`, `show_detail_links` (sysadmins only) and `actor_names` (the owner's name for actor-less rows); "Load more" (`load_more_href`) links to `older_activities_url`.
- **Core assets**: as My Organisations.

---

### User Permission settings (`/user/permission/<id>`, sysadmins only)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/user/permission.html`
  - Extends `v2/user-dashboard-base.html`; another user's page gets the profile header. A fieldset of `c-checkbox` rows (`.v2-checkbox-row()`) and a `c-button` submit.
  - The `hdx_user_permission.read` view flashes "Permissions updated." and redirects after a save; unknown ids give 404.
- **Core assets**: as My Organisations.

---

### API Tokens settings (`/user/<id>/api-tokens`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/user/api_tokens.html`
  - Extends `v2/user-dashboard-base.html`; another user's page gets the profile header. A create form (`text-field.html`, `select.html`, `c-button`) and the token list (`user/snippets/api_token_list.html` → `table.html`, a tertiary `c-button` Revoke form per row).
  - `HDXApiTokenView` (`hdx_user.api_tokens`, same URL as core's `user.api_tokens`) runs a bare `user_show`, 404s unknown ids and flashes the new token through `user/snippets/api_token_created.html` (`c-copy-button`). Revoking stays core's `user.api_token_revoke`.
- **Core assets**: as My Organisations.

---

### Notifications Settings (`/user/notifications/<id>`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/user/notifications.html`
  - Extends `v2/user-dashboard-base.html`; another user's page (sysadmins only) gets the profile header and a read-only list. One `c-dataset-card` per subscription in a `c-dataset-card-list` `<ul>`: "{Type}: {title}", `meta_items` (Update type / Receive notifications / Update frequency), and, on your own page when the subscription has an active token, a secondary Unsubscribe button in the card's `caller()` actions row.
  - Unsubscribe fills and opens the 051 drawers (`notification_platform/unsubscribe_drawers.html`, also included by `modals.html`); `onUnsubscribeSubmit` posts; closing the success drawer reloads the page.
  - The `hdx_user.notifications` view uses `_extra_template_variables()` and drops subscriptions whose object is gone or unreadable.
- **Core assets**: as My Organisations, plus `notification-platform-util-scripts` and `v2-notifications-settings-page-scripts` on your own page when it has subscriptions.

---

### Profile and Password settings (`/user/edit/<id>`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/user/edit_user_form.html`
  - Extends `v2/user-dashboard-base.html`; the profile header shows for every viewer (own page included). A profile + password form of `c-form-field`s with errors under each field.
  - Sysadmin viewers also get two-step verification (a `c-drawer` driven by `v2/pages/user-profile.js`, calling the `hdx_user` `configure_mfa` endpoints) and Delete account (a `c-drawer` posting to core `user.delete`; maintainers get `v2/maintainer-datasets-list.html` and a disabled Confirm).
  - `HDXEditView` is unchanged, except that `get` no longer sets `g.totp_secret`.
- **Core assets**: as My Organisations, plus `v2-user-profile-page-scripts` for sysadmin viewers.

---

### All Sysadmins (`/ckan-admin`, sysadmins only)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/admin/index.html` (HDX override of core's; core `admin.index` view unchanged)
  - Extends `v2/sysadmin-base.html` (menu from `h.hdx_get_sysadmin_nav_sections()`, `<title>` "{page} | Sysadmin"), which extends `v2/dashboard-base.html`. Children set `nav_active` and `page_label`. The menu has every item for sysadmins and only the items they may open for other users.
  - `v2/list-header.html` (h1 + count + subtitle); `c-user-item` rows (`h.hdx_get_user_info` per row) in a `c-user-item-grid`, each with a one-click Remove form to core `user.sysadmin`, except the site user's and your own; a Promote form with `select.html` `searchable` loading users from core `/api/2/util/user/autocomplete` (`data-source`).
- **New components**: `v2/components/user-item.html` (`c-user-item`, `c-user-item-grid`).
- **Core assets**: `hdx_theme/v2-search-page-styles`, `hdx_theme/v2-dashboard-page-styles`, `hdx_theme/v2-sysadmin-page-styles`, `hdx_theme/v2-select2-styles` / `v2-select2-scripts`.

---

### All Users (`/user/`, any logged-in user)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/user/list.html` (HDX override of core's; core `user.index` view, parameters and auth unchanged)
  - Extends `v2/sysadmin-base.html`; non-sysadmins get no subtitle and no emails (breadcrumb Home / All Users).
  - `v2/list-header.html` (h1 + `page.item_count`); a GET search form submitting only `q`; `c-user-item` rows in a `c-user-item-grid`, with "- {email}" `meta` for sysadmin viewers; "No users found." (`.hdx-v2-dashboard-empty`) when empty; `c-pagination` carrying `q` and `order_by`. No sort or page-size controls.
- **Core assets**: as All Sysadmins, without the select2 bundles.

---

### HDX Connect Dashboard (`/ckan-admin/requests_data`, sysadmins and request-data permission holders)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/admin/all_requests_data.html` (HDX override; the `ckanext-requestdata` view is unchanged)
  - Extends `v2/sysadmin-base.html`. Body: `v2/hdx-connect-sections.html` with `groups` (one New / Open / Archived set per organisation, no Archived sort); a CSV / JSON Download navigate `c-dropdown` in the header's `caller()` slot.
  - Organisation filter (checklist `c-dropdown`) in the right column / MD/SM overlay; `hdx-connect.js` writes `filter_by_organizations=a,b`.
- **Core assets**: as All Users, plus `hdx_theme/v2-hdx-connect-page-styles`, `v2-search-page-scripts` and `v2-hdx-connect-scripts`.

---

### Package Links (`/ckan-admin/package-links/show`, sysadmins and quick-links permission holders)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/admin/package_links.html`; view `views/package_links_custom_settings.py` (`show` passes the stored list as `items`; `update` / `delete` unchanged apart from 400 on a missing title or a non-integer `order`, `''` for an absent `package_list`, and appending an unknown id).
  - Extends `admin/config-item-base.html` (on `v2/sysadmin-base.html`; the page sets its labels, endpoints, id prefix and fields snippet): `v2/list-header.html` (h1 + subtitle, no count); one `c-config-item` per stored item in a `c-config-item-list`, fields from `admin/snippets/package_link_fields.html`, plus a `<template>` copy for New Item.
  - `components/config-item.js`: Sortable drag on the card header, collapse, Delete (queued until Save), New Item, required Title / URL (`hdxV2.setFieldError`), and Save: sequential POSTs (deletes, then one update per card with `order` = position), reload on success, error `c-alert` otherwise; a retry neither recreates new items nor resends finished deletes.
- **New components**: `v2/components/config-item.html` (`c-config-item`, `c-config-item-list`).
- **Core assets**: as All Users, plus `hdx_theme/v2-config-item-scripts`.

---

### Products Menu (`/ckan-admin/quick-links/show`, sysadmins and quick-links permission holders)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/admin/quick_links.html`; view `views/quick_links_custom_settings.py` (`show` passes the stored list as `items`; `update` / `delete` unchanged apart from 400 on a missing title or URL or a non-integer `order`, and appending an unknown id).
  - Extends `admin/config-item-base.html`, as Package Links (same structure and `components/config-item.js` behaviour); fields from `admin/snippets/quick_link_fields.html` (Title, URL, Open in a new tab, Archived).
  - The stored list (`hdx.quick_links.config`) feeds the header / offcanvas / footer Products menus and `/crisis-pages`.
- **Core assets**: as Package Links.

---

### Homepage Highlights (`/ckan-admin/carousel/show`, sysadmins and carousel permission holders)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/admin/carousel.html`; view `views/custom_settings.py` (`show` passes the stored list as `items`; every view aborts 403 without the permission; `update` returns 400 on a missing title or URL, a non-integer `order` or a failed upload, stores a new file before deleting the old one, and appends an unknown id).
  - Extends `admin/config-item-base.html` with `list_layout='grid'` (`c-config-item-list--grid`: two columns from MD); fields from `admin/snippets/homepage_highlight_fields.html`: Upload new thumbnail (`c-image-upload` with `preview='l'`, no Link or Remove, PNG, GIF or JPEG files up to 50KB and exactly 550px wide unless the page URL has `overrideImage=true`), Title, URL, Open in a new tab; the stored description / embed / buttonText as hidden inputs.
  - `components/config-item.js` posts each card's chosen file as `graphic_upload`; `image-upload.js` initialises a New Item card's uploader on its `config-item:add` event.
  - The stored list (`hdx.carousel.config`) feeds the homepage highlights (first three items).
- **Core assets**: as Package Links.

---

### Custom Pages (`/ckan-admin/pages/show`, `/page/new`, `/page/edit/<id>`, sysadmins and manage-crisis permission holders)

- **Templates**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/admin/pages.html` (listing) and `templates/pages/edit_page.html` (form); views `views/custom_pages.py` and `ckanext-hdx_pages` `views/light_page.py` (POST contract, 404s and redirects as v1).
  - Both extend `v2/sysadmin-base.html`; the form's crumb is Home / Sysadmin / Custom Pages / {Create | Edit custom page}.
  - Listing: `v2/list-header.html` with a "Create new page" button; `table.html` (Title / Slug `c-text-link`s to the slug URL with `hdx_click_stopper`, raw Type / Archived / Ongoing / Status, Edit + Delete), sorted client-side by DataTables (`pages/custom-pages.js`); one delete `c-drawer` per row (`admin/snippets/custom_page_delete_drawer.html`).
  - Form: numbered step links (`anchor-links.html`, `c-anchor-links--numbered`, heading "On this page") replace the menu at XL; intro and required note under the h1; numbered groups on `hdx-v2-content-columns--stack`. Describe custom page: Title, Display page title, Type fieldset (`c-radio` with URL descriptions), `c-slug-preview` URL whose prefix follows Type, Status fieldset, Location (cyan chips), Keywords, Tags (Location and Tags `select.html` `multiple` Select2). Build sections: `c-config-item` cards in form mode with Move up / down and a footer Delete (`admin/snippets/custom_page_section_fields.html`); `pages/custom-page-form.js` shows fields per section type and renumbers the posted sections to the card order.
- **Core assets**: as All Users; the listing adds `hdx_theme/v2-datatable-scripts` and `v2-custom-pages-page-scripts`; the form adds `hdx_theme/v2-select2-styles` / `-scripts`, `v2-slug-preview-scripts`, `v2-config-item-scripts` and `v2-custom-page-form-page-scripts`.

---

### Organisation page (`/organization/<name>`)

- **Templates** (one per tab, all extend `v2/page.html` and share the `v2/org-hero.html` hero — `c-page-header` + `c-tabs`):
  - Datasets: `organization/read.html` (reuses the search-page list/filters)
  - Activity: `organization/activity_stream.html`
  - Stats: `organization/stats.html` (Chart.js via `hdx_theme/v2-chart-scripts`)
  - Members: `organization/members.html` (role-grouped `c-member-list-card` list, right-side sidebar, one-click `c-dropdown--link` change-role/approve dropdowns, remove/leave + group-message drawers)
  - Requested Data: `requestdata/organization_requested_data.html` (HDX core override of the `ckanext-requestdata` view; `v2/hdx-connect-sections.html` body, Maintainer filter in the search-page filter column / overlay)
- **Core assets**: `hdx_theme/v2-org-page-styles` on every tab; plus per tab: `v2-search-page-styles`/`-scripts` (Datasets), `v2-chart-scripts` (Stats), `hdx_theme/v2-org-members-page-scripts` (Members: `url-nav.js` + `org-members-page.js`), `v2-search-page-styles`/`-scripts` + `v2-hdx-connect-page-styles` + `v2-hdx-connect-scripts` (Requested Data).

---

### Contact Contributor page (`/dataset/<name>/contact-contributor`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/package/contact_contributor.html`
  - Extends `v2/page.html`.
- **Core assets**: `hdx_theme/v2-contact-contributor-page-styles`.

---

### Signup flow (`/signup/`)

- **Templates**: Five pages in `ckanext-hdx_theme/ckanext/hdx_theme/templates/onboarding/signup/`:
  `value-proposition.html` (tier selection), `user-info.html` (step 1 form),
  `verify-email.html` (step 2), `change-email.html` (step 2b), `account-validated.html` (step 3).
  All extend `v2/page.html`. Layout vars set on every page: `outer_row_class='hdx-v2-signup-outer-row'`,
  `breadcrumb_row_class='hdx-v2-breadcrumb-row--white'`, `content_class='hdx-v2-content-columns__content'`.
- **New components**: `v2/components/signup-tier.html` (`c-signup-tier`) — tier selection card with
  default (gray) and primary (blue) variants, numbered feature badges; `v2/components/step-pager.html`
  (`c-step-pager`) — horizontal 3-step progress bar, pure CSS (no JS).
- **Core assets**:
  - `hdx_theme/v2-signup-page-styles` — page layout (`v2/pages/signup.css`) — all 5 pages
  - `hdx_theme/v2-signup-scripts` — `onboarding/came-from-input.js` + `onboarding/confirm-page-leave.js` (both converted to vanilla JS in place) — user-info and change-email pages
  - `hdx_theme/v2-form-validator-scripts` — `v2/form-validator.js` — user-info and change-email pages
  - Legacy `hdx-verify-email-scripts` — verify-email page only
- **Constants**: string copy in `ckanext/hdx_theme/helpers/ui_constants/onboarding/` (one file per page).
- **Analytics**: `hdx_click_stopper` modules on tier CTA buttons preserved; `analytics_account_type` block in account-validated preserved.

---

### Org join / create flow (`/org/join/*`, `/org/request/*`)

- **Templates**: `org/join/find_organisation.html`, `confirm_organisation.html`, `reason_request.html`, `completed.html` and `org/request/org_new_request.html`, `completed_request.html`. All extend `v2/page.html` with the signup layout variables and shell (`hdx-v2-signup-form-page`, 3-step `c-step-pager`); views and schema are unchanged.
  - Find: `c-info-box` + `select.html` `searchable=True` (Select2, `hdx-v2` theme, `select.js`); `?selected=` preselects.
  - Confirm / Reason: an error `c-alert` instead of the form when `organization_show` finds no org.
- **Core assets**: `hdx_theme/v2-signup-page-styles`; plus `hdx_theme/v2-select2-styles` / `v2-select2-scripts` on Find and `hdx_theme/v2-org-request-page-styles` on Confirm and Reason.
- **Constants**: `helpers/ui_constants/onboarding/` (one file per page).

---

### Edit / create organisation (`/organization/edit/<name>`, `/organization/new`)

- **Templates**: `organization/edit.html` and `organization/new.html` extend `v2/page.html` with the signup layout variables and shell; both render the standalone form `organization/new_organization_form.html`, which branches on `action`. Core `EditGroupView` / `CreateGroupView` are unchanged.
  - The form: numbered sections, `c-slug-preview` for the URL, `c-image-upload` for the logo (`customization.image_rect`, resolved by the `hdx_organization_logo_url` helper), hidden `customization` / `visualization_config` carrying what the form doesn't edit.
  - After a failed save `data` is the posted form; the Delete / Restore gate, breadcrumb and Cancel read `group_dict`.
  - Edit: Delete `c-drawer` (core `organization.delete`, disabled while the org has datasets) or a Restore form (`hdx_org.restore`).
- **Core assets**: `hdx_theme/v2-signup-page-styles`, `v2-org-edit-page-styles`, `v2-slug-preview-scripts`, `v2-org-edit-page-scripts`.

---

### Edit / create location (`/group/edit/<name>`, `/group/new`, sysadmins only)

- **Templates**: `group/edit.html` and `group/new.html` extend `v2/page.html` with the signup layout variables and shell; both render the standalone form `group/new_group_form.html`, which branches on `action`. Core `EditGroupView` / `CreateGroupView` are unchanged.
  - The form: no sections, `c-slug-preview` for the URL, the v1 field set. A save deletes every stored extra the form doesn't post (core `group_dict_save`), so the field set must stay complete.
  - After a failed save `data` is the posted form; the breadcrumb, Delete gate and drawer read `group_dict`.
  - Edit: Delete `c-drawer` (core `group.delete`); `HDXGroupPlugin.delete` invalidates the group caches.
- **Core assets**: `hdx_theme/v2-signup-page-styles`, `v2-slug-preview-scripts`.

---

### Showcase add / edit / manage datasets (`/showcase/new`, `/showcase/edit/<id>`, `/showcase/manage_datasets/<id>`)

- **Templates**: HDX `showcase/edit_base.html` is the v2 base (no `ckan_extends`): signup layout variables and shell, breadcrumb, H1 and, on Edit / Manage, `c-tabs`. `showcase/new.html`, `edit.html` and `manage_datasets.html` set `showcase_page` and fill `showcase_content`. The upstream `ckanext-showcase` views are unchanged.
  - The form `showcase/new_package_form.html` branches on `action`: `c-slug-preview`, a tag Select2 (`tag_string` posts one value per tag), `c-image-upload` (upstream uploader trio), and the dataviz section for gallery-permission holders, revealed by `pages/showcase-form.js` (`hdxV2.wireReveal`). A save replaces the whole showcase, so the field set must stay complete (only `dataviz_label` is dropped on purpose).
  - After a failed save `data` is the posted form (`tag_string` may be a list); the breadcrumb, tabs, Delete gate and drawer read `pkg_dict`.
  - Manage: `c-dataset-card`s in two `v2/list-header.html` sections, each with its own Add / Remove POST form (`bulk_action.*` + `dataset_<id>`); the upstream redirect drops the search query.
- **Core assets**: `hdx_theme/v2-signup-page-styles`; form: `v2-select2-styles`, `v2-slug-preview-scripts`, `v2-select2-scripts`, `v2-showcase-form-page-scripts`; Manage: `v2-search-page-styles`, `v2-showcase-manage-page-scripts`.

---

### Add / Edit dataset form (`/contribute/new`, `/contribute/edit/<id>`)

- **Templates**: `contribute_flow/create_edit.html` on `v2/page.html`, loaded in the `#addDataPopup` iframe (`v2/contribute-popup.html`, `contributeAddDetails` in `v2/contribute.js`); its header passes `show_add_data=False` and `contribute_widget` is empty. File card fields: `contribute_flow/snippets/resource_fields.html`; Suggest a new tag drawer: `contribute_flow/snippets/request_tags_drawer.html`. The `/contribute/*` views and their JSON contract are unchanged.
  - The form has `novalidate`: `pages/dataset-form.js` posts `/contribute/validate`, then the metadata (the named fields of the `[data-dataset-form-fields]` sections, empty values dropped), then each changed file through `resource_create` / `resource_update` (the full resource dict), queued deletions and `package_resource_reorder`, then sends the top window to the dataset.
  - Share modes toggle asterisks / `required` (`data-required-modes`) and sections (`data-share-hide` / `data-share-show`); the 12 quick-edit anchor ids (`hdx-quick-edit`) stay on the form fields.
- **Core assets**: `hdx_theme/v2-select2-styles`, `v2-dataset-form-page-styles`; `v2-select2-scripts`, `v2-slug-preview-scripts`, `v2-config-item-scripts`, `v2-dataset-form-page-scripts`; Dropbox `dropins.js` and Google `gsi/client` script tags.

---

### Signals page (`/signals`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/landing_pages/signals.html`
  - Extends `v2/page.html`. Full v2 implementation — see `requirements/054-signals-landing-page.md`.
  - Two-column layout at XL: sticky `c-anchor-links` sidebar (5 items) + main content.
  - Hero via `c-page-header` with bell-icon CTA (`cta_icon_src='v2/icons/bell.svg'`); off-white hero row with border-bottom at SM/MD.
  - Featured signals carousel: 3 `c-signal-card` slides in `.hdx-v2-signals-cards`; dots-only nav; Hammer.js swipe; static 3-column flex at XL.
  - Sections: Sign up (Mailchimp form with v2 buttons + `info-icon.html` for HRP tooltip), Data Coverage (`c-content-card` grid), Signals Map (600px iframe), Resources (`c-content-card` grid), FAQ (`c-accordion`), Partners (flex-wrap `<img>` logos).
  - UI copy from `h.HDX_CONST('UI_CONSTANTS')['LANDING_PAGES']['SIGNALS_LANDING_PAGE']`.
- **Core assets**:
  - `hdx_theme/v2-carousel-scripts` — Hammer.js + `carousel.js`; loaded explicitly in template before page scripts.
  - `hdx_theme/v2-signals-landing-page-scripts` — `v2/signals-carousel.js` (carousel init) + `landing_pages/hdx_signals.js` (form logic: vanilla JS, `is-disabled` class for submit button).
  - `hdx_theme/v2-signals-landing-page-styles` — `v2/pages/signals-landing.css` (`signal-card` styles come from `v2-components-styles`).

---

### HAPI page (`/hapi`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/landing_pages/hapi.html`
  - Extends `v2/page.html`. Full v2 implementation — see `requirements/053-hdx-hapi-landing-page.md`.
  - Two-column layout at XL: sticky `c-anchor-links` sidebar + main content.
  - Hero via `c-page-header` with `subtitle` param; grey background on hero row only (`hdx-v2-hapi-header-section`); body row white.
  - Sections: Data Availability (iframe), Be Inspired (`c-content-card` grid 2×2), FAQ (`c-accordion`), Partners (CSS Grid `repeat(5,1fr)` of `<img>` logos).
  - UI copy from `h.HDX_CONST('UI_CONSTANTS')['LANDING_PAGES']['HAPI_LANDING_PAGE']`.
- **Core assets**: `hdx_theme/v2-hapi-landing-page-styles`.

---

## Quick path index

- HDX templates: `ckanext-hdx_theme/ckanext/hdx_theme/templates/`
- HDX BEM HTML (legacy): `ckanext-hdx_theme/ckanext/hdx_theme/templates/bem.blocks/`
- HDX V2 component templates: `ckanext-hdx_theme/ckanext/hdx_theme/templates/v2/components/`
- HDX LESS (legacy): `ckanext-hdx_theme/ckanext/hdx_theme/less/`
- HDX V2 component styles: `ckanext-hdx_theme/ckanext/hdx_theme/less/v2/components/`
- HDX design tokens (v2): `ckanext-hdx_theme/ckanext/hdx_theme/less/v2/foundation.less`
- HDX V2 compiled CSS: `ckanext-hdx_theme/ckanext/hdx_theme/fanstatic/v2/components/`
- HDX fanstatic (CSS/JS sources): `ckanext-hdx_theme/ckanext/hdx_theme/fanstatic/`
- HDX webassets bundles: `ckanext-hdx_theme/ckanext/hdx_theme/fanstatic/webassets.yml`
- CKAN core templates: `ckan/templates/`
- CKAN core JS bundles: `ckan/public/base/javascript/webassets.yml`
- CKAN core vendor bundles: `ckan/public/base/vendor/webassets.yml`

---

### V2 Component Demo (`/components`)

- **Template**: `ckanext-hdx_theme/ckanext/hdx_theme/templates/v2/components.html`
  - Extends `templates/v2/page.html` (v2 layout scaffold).
  - **Purpose**: Demo page rendering all v2 components side-by-side for development verification.
- **Non-prod only**: returns 404 when the `ckan.site_url` host is `data.humdata.org` (`components()` in `views/landing_pages.py`).
- **Core assets**:
  - `hdx_theme/v2-components-styles` — all v2 component styles (loaded by `v2/page.html`).
  - `hdx_theme/v2-components-scripts` — all v2 component JS (loaded by `v2/page.html`).
  - `hdx_theme/v2-select2-styles` / `v2-select2-scripts` — Select2 for the searchable-select demo (loaded by the template).

---

## V2 JavaScript Patterns

New v2 JavaScript is vanilla — no jQuery; the exceptions are the Select2 API calls in `fanstatic/v2/components/select.js` (and page JS that listens to or sets a Select2 field: Select2 fires `change` through jQuery only) and core's slug plugins (`$.url.slugify`, `$.fn.slug`) in `fanstatic/v2/components/slug-preview.js` (jQuery is already loaded by `hdx_theme/ckan`). Follow these patterns consistently.

### No jQuery

| jQuery | Vanilla |
|--------|---------|
| `$('#id')` | `document.getElementById('id')` |
| `$('.cls')` | `document.querySelector('.cls')` / `querySelectorAll` |
| `el.on('event', fn)` | `el.addEventListener('event', fn)` |
| `$.ajax(...)` | `fetch(url, { method, headers, body: new URLSearchParams(data) })` |
| `el.trigger('event')` | `el.dispatchEvent(new CustomEvent('event'))` |
| `el.attr('hidden', '')` | `el.setAttribute('hidden', '')` |
| `el.removeAttr('hidden')` | `el.removeAttribute('hidden')` |

### Show / hide

Use the `hidden` attribute, not Bootstrap `d-none`:
```js
element.setAttribute('hidden', '');   // hide
element.removeAttribute('hidden');    // show
```

### Drawer factory

```js
var handle = window.hdxV2Drawer('drawerId');
handle.open();
handle.close();
```

The factory is in `fanstatic/v2/components/drawer.js` (part of `v2-components-scripts`). Drawers dispatch `drawer:close` as a `CustomEvent`; listen with `addEventListener('drawer:close', fn)`.

### Form validation (v2)

Add `data-hdx-v2-form-validator` to a `<form>` element. The validator (`fanstatic/v2/form-validator.js`) auto-inits on `DOMContentLoaded`. Load `hdx_theme/v2-form-validator-scripts` on the page. Do **not** use `data-module="hdx-form-validator"` on v2 pages.

**Error display — `c-search-input` fields**: the validator adds `c-search-input--error` to the input wrapper; a sibling `<span class="c-search-input__error">` (always rendered by the snippet, empty by default) is revealed via the CSS sibling rule `&--error ~ &__error { display: block }`. Server-side errors pre-populate the span and pre-add the modifier class from the template. No `style.display` manipulation — CSS drives visibility entirely.

**Error display — `c-checkbox` fields**: same pattern — `c-checkbox--error` on the `.c-checkbox` wrapper drives a sibling `<span class="c-checkbox__error">` via CSS. The snippet renders the empty span after the label, unless `error_slot=false` (for fields that are never validated).

Pass `data-validation-error="…"` (via `input_attrs` / `attrs`) for the inline error text. Fields using `data-live-feedback` use the `c-form-validator__live-feedback` panel as the primary error UI and may omit `data-validation-error`.

---

## Guidance for V2 Development

1. **CSS/BEM conventions** — See [**redesign/CONVENTIONS.md**](redesign/CONVENTIONS.md) for BEM prefixes, media query nesting, breakpoints, container usage, and token rules.

2. **Build in pairs** — Every component needs an HTML snippet (`templates/v2/components/component-name.html`) and LESS styles (`less/v2/components/component-name.less`).

3. **Page migrations** — Migrate pages by switching `{% extends %}` to `v2/page.html`, removing the holding-state `header_core`/`styles`/`scripts` overrides, replacing `bem.blocks/` snippets with `templates/v2/components/` equivalents, and registering any new bundles in `webassets.yml`.

4. **Keep old stack untouched** — Old templates and assets stay in place until all pages are migrated.

5. **Update LLM docs** — When architecture changes, update [**redesign/PROGRESS.md**](redesign/PROGRESS.md) and [**redesign/requirements/STATUS.md**](redesign/requirements/STATUS.md).

