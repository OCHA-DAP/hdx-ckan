"""
Tests that the ckanext-showcase pages don't take the acting user from the X-Forwarded-For header.
They are here, and not in ckanext-showcase, because hdx_dataviz decides who can manage showcases.
"""

from typing import Dict, Tuple, cast

import pytest

import ckan.model as model
import ckan.plugins.toolkit as tk
import ckan.tests.factories as factories
from ckan.types import Context

from ckanext.hdx_dataviz.tests import generate_test_showcase, USER, SYSADMIN, ORG, LOCATION
from ckanext.hdx_theme.tests.hdx_test_util import post_with_csrf
from ckanext.showcase.model import ShowcasePackageAssociation

_get_action = tk.get_action
_url_for = tk.url_for

VISITOR_IP = '203.0.113.7'

# The accounts that can use each page: organization editors can change the showcases of a dataset from the
# dataset's page, but they can't open the showcase's own management pages
SYSADMIN_IDENTITIES = ['sysadmin_name', 'sysadmin_email']
ALL_IDENTITIES = SYSADMIN_IDENTITIES + ['maintainer_id']
PAGES_AND_IDENTITIES = [('dataset_page', identity) for identity in ALL_IDENTITIES] + \
                       [('showcase_page', identity) for identity in SYSADMIN_IDENTITIES]


def _create_dataset(name: str, private: bool) -> Dict:
    context = cast(Context, {'model': model, 'session': model.Session, 'user': SYSADMIN})
    return _get_action('package_create')(context, {
        'package_creator': 'test function',
        'private': private,
        'dataset_date': '[1960-01-01 TO 2012-12-31]',
        'caveats': 'These are the caveats',
        'license_id': 'hdx-other',
        'license_other': 'TEST OTHER LICENSE',
        'methodology': 'This is a test methodology',
        'dataset_source': 'Test data',
        'name': name,
        'title': 'Title of ' + name,
        'notes': 'This is a test dataset',
        'groups': [{'name': LOCATION}],
        'owner_org': ORG,
        'data_update_frequency': '30',
        'maintainer': USER,
        'resources': [{'url': 'https://hdx.hdxtest.org/test.csv', 'url_type': 'api', 'resource_type': 'api',
                       'format': 'CSV', 'name': 'test.csv'}],
    })


@pytest.fixture()
def private_dataset(setup_user_data) -> Dict:
    return _create_dataset('forwarded-for-private-dataset', True)


@pytest.fixture()
def showcase(setup_user_data) -> Dict:
    showcase_dict = generate_test_showcase(SYSADMIN, 'forwarded-for-showcase', False)
    # the permission checks read the saved extras, as they do in a real request
    model.Session.remove()
    return showcase_dict


@pytest.fixture(params=ALL_IDENTITIES)
def spoofed_headers(request, setup_user_data) -> Dict[str, str]:
    """The headers of an anonymous request that names an account in X-Forwarded-For."""
    identities = {
        'sysadmin_name': SYSADMIN,
        'sysadmin_email': model.User.get(SYSADMIN).email,
        # package_show gives this id to everybody; here it's an editor of the dataset's organization
        'maintainer_id': model.User.get(USER).id,
    }
    return {'X-Forwarded-For': identities[request.param]}


def _logged_in_headers(username: str) -> Dict[str, str]:
    token = factories.APIToken(user=username, expires_in=2, unit=60 * 60)['token']
    return {'Authorization': token, 'X-Forwarded-For': VISITOR_IP}


def _is_linked(dataset: Dict, showcase: Dict) -> bool:
    model.Session.rollback()
    return ShowcasePackageAssociation.exists(package_id=dataset['id'], showcase_id=showcase['id'])


def _link_request(page: str, action: str, dataset: Dict, showcase: Dict) -> Tuple[str, Dict[str, str]]:
    """The url and form data that link or unlink the dataset and the showcase on the given page."""
    if page == 'dataset_page':
        field = 'showcase_added' if action == 'link' else 'remove_showcase_id'
        return _url_for('showcase_blueprint.dataset_showcase_list', id=dataset['id']), {field: showcase['id']}
    button = 'bulk_action.showcase_add' if action == 'link' else 'bulk_action.showcase_remove'
    return (_url_for('showcase_blueprint.manage_datasets', id=showcase['id']),
            {button: 'submit', 'dataset_' + dataset['id']: 'on'})


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index')
class TestForwardedForIsNotAnIdentity(object):
    """Anonymous visitors must not get the rights of the account they name in X-Forwarded-For."""

    def test_private_dataset_is_not_shown(self, app, private_dataset: Dict, spoofed_headers: Dict):
        response = app.get(_url_for('showcase_blueprint.dataset_showcase_list', id=private_dataset['id']),
                           headers=spoofed_headers)

        assert response.status_code == 401
        assert private_dataset['title'] not in response.body

    @pytest.mark.parametrize('spoofed_headers', SYSADMIN_IDENTITIES, indirect=True)
    def test_draft_showcase_is_not_shown(self, app, showcase: Dict, spoofed_headers: Dict):
        model.Package.get(showcase['id']).state = 'draft'
        model.Session.commit()

        response = app.get(_url_for('showcase_blueprint.read', id=showcase['id']), headers=spoofed_headers)

        assert response.status_code == 401
        assert showcase['title'] not in response.body

    @pytest.mark.parametrize('spoofed_headers', SYSADMIN_IDENTITIES, indirect=True)
    @pytest.mark.parametrize('endpoint', ['manage_datasets', 'delete'])
    def test_management_page_is_not_shown(self, app, showcase: Dict, spoofed_headers: Dict, endpoint: str):
        response = app.get(_url_for('showcase_blueprint.' + endpoint, id=showcase['id']), headers=spoofed_headers)

        assert response.status_code == 401

    @pytest.mark.parametrize('action', ['link', 'unlink'])
    @pytest.mark.parametrize('page, spoofed_headers', PAGES_AND_IDENTITIES, indirect=['spoofed_headers'])
    def test_links_are_not_changed(self, app, private_dataset: Dict, showcase: Dict, spoofed_headers: Dict,
                                   page: str, action: str):
        linked_before = action == 'unlink'
        if linked_before:
            ShowcasePackageAssociation.create(package_id=private_dataset['id'], showcase_id=showcase['id'])
        url, data = _link_request(page, action, private_dataset, showcase)

        response = post_with_csrf(app, url, data=data, headers=spoofed_headers, follow_redirects=False)

        assert _is_linked(private_dataset, showcase) == linked_before
        # not a 400, which would mean that only the CSRF check stopped the request
        assert response.status_code == 401


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index')
class TestLegitimateRequestsBehindAProxy(object):
    """The same pages keep working for real visitors, whose X-Forwarded-For has IP addresses."""

    @pytest.mark.parametrize('forwarded_for', [None, VISITOR_IP, VISITOR_IP + ', 10.0.0.1'],
                             ids=['no_header', 'one_ip', 'ip_chain'])
    def test_anonymous_sees_public_pages(self, app, showcase: Dict, forwarded_for: str):
        dataset = _create_dataset('forwarded-for-public-dataset', False)
        headers = {'X-Forwarded-For': forwarded_for} if forwarded_for else {}

        for endpoint, entity in (('read', showcase), ('dataset_showcase_list', dataset)):
            response = app.get(_url_for('showcase_blueprint.' + endpoint, id=entity['id']), headers=headers)

            assert response.status_code == 200, endpoint
            assert entity['title'] in response.body

    @pytest.mark.parametrize('endpoint', ['manage_datasets', 'delete'])
    def test_sysadmin_sees_management_page(self, app, showcase: Dict, endpoint: str):
        response = app.get(_url_for('showcase_blueprint.' + endpoint, id=showcase['id']),
                           headers=_logged_in_headers(SYSADMIN))

        assert response.status_code == 200

    @pytest.mark.parametrize('page, username', [('dataset_page', USER), ('showcase_page', SYSADMIN)])
    def test_logged_in_user_changes_links(self, app, private_dataset: Dict, showcase: Dict, page: str,
                                          username: str):
        headers = _logged_in_headers(username)
        for action, linked_after in (('link', True), ('unlink', False)):
            url, data = _link_request(page, action, private_dataset, showcase)

            response = app.post(url, data=data, headers=headers, follow_redirects=False)

            assert response.status_code == 302, action
            assert _is_linked(private_dataset, showcase) == linked_after, action
