from typing import Dict, cast
from unittest import mock

import pytest

import ckan.model as model
import ckan.plugins.toolkit as tk
import ckan.tests.factories as factories
from ckan.types import Context

from ckanext.hdx_theme.tests.conftest import STANDARD_USER, SYSADMIN_USER
from ckanext.hdx_theme.tests.hdx_test_util import post_with_csrf

_get_action = tk.get_action
h = tk.h

VISITOR_IP = '203.0.113.7'


def _set_private(dataset_id: str) -> None:
    context = cast(Context, {'model': model, 'session': model.Session, 'user': SYSADMIN_USER})
    _get_action('package_patch')(context, {'id': dataset_id, 'private': True})


def _metadata_urls(dataset: Dict) -> Dict[str, str]:
    return {
        'dataset': h.url_for('hdx_dataset.package_metadata', id=dataset['id'], format='json'),
        'resource': h.url_for('hdx_dataset.resource_metadata', id=dataset['id'],
                              resource_id=dataset['resources'][0]['id'], format='json'),
    }


@pytest.fixture(params=['sysadmin_name', 'sysadmin_email', 'maintainer_id'])
def spoofed_headers(request, dataset_with_uploaded_resource: Dict) -> Dict[str, str]:
    """The headers of an anonymous request that names an account in X-Forwarded-For."""
    identities = {
        'sysadmin_name': SYSADMIN_USER,
        'sysadmin_email': model.User.get(SYSADMIN_USER).email,
        # package_show gives this id to everybody; here it's an editor of the dataset's organization
        'maintainer_id': dataset_with_uploaded_resource['maintainer'],
    }
    return {'X-Forwarded-For': identities[request.param]}


@pytest.fixture()
def editor_headers(dataset_with_uploaded_resource: Dict) -> Dict[str, str]:
    token = factories.APIToken(user=STANDARD_USER, expires_in=2, unit=60 * 60)['token']
    return {'Authorization': token, 'X-Forwarded-For': VISITOR_IP}


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index')
class TestForwardedForIsNotAnIdentity:
    """Anonymous visitors must not get the rights of the account they name in X-Forwarded-For."""

    @pytest.mark.parametrize('entity', ['dataset', 'resource'])
    def test_private_metadata_is_not_served(self, app, dataset_with_uploaded_resource: Dict,
                                            spoofed_headers: Dict, entity: str):
        _set_private(dataset_with_uploaded_resource['id'])

        response = app.get(_metadata_urls(dataset_with_uploaded_resource)[entity], headers=spoofed_headers)

        assert response.status_code == 404

    def test_edit_form_is_not_served(self, app, dataset_with_uploaded_resource: Dict, spoofed_headers: Dict):
        _set_private(dataset_with_uploaded_resource['id'])

        response = app.get(h.url_for('hdx_contribute.edit', id=dataset_with_uploaded_resource['id']),
                           headers=spoofed_headers)

        assert response.status_code == 403
        assert dataset_with_uploaded_resource['title'] not in response.body

    def test_contact_form_still_requires_login(self, app, dataset_with_uploaded_resource: Dict,
                                               spoofed_headers: Dict):
        response = app.get(h.url_for('hdx_dataset.contact_contributor', id=dataset_with_uploaded_resource['id']),
                           headers=spoofed_headers, follow_redirects=False)

        assert response.status_code == 302
        assert '/sign-in?info_message_type=contact-contributor' in response.headers['Location']

    def test_dataset_is_not_purged(self, app, dataset_with_uploaded_resource: Dict, spoofed_headers: Dict):
        dataset_id = dataset_with_uploaded_resource['id']

        with mock.patch('ckanext.hdx_package.actions.delete.file_remove'):
            response = post_with_csrf(app, h.url_for('hdx_dataset.delete', id=dataset_id), data={'delete': ''},
                                      headers=spoofed_headers, follow_redirects=False)

        model.Session.rollback()
        pkg = model.Package.get(dataset_id)
        assert pkg is not None, 'The dataset was purged by an anonymous request'
        assert pkg.state == 'active'
        # not a 400, which would mean that only the CSRF check stopped the request
        assert response.status_code == 403


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index')
class TestLegitimateRequestsBehindAProxy:
    """The same pages keep working for real visitors, whose X-Forwarded-For has IP addresses."""

    @pytest.mark.parametrize('entity', ['dataset', 'resource'])
    @pytest.mark.parametrize('forwarded_for', [None, VISITOR_IP, VISITOR_IP + ', 10.0.0.1'],
                             ids=['no_header', 'one_ip', 'ip_chain'])
    def test_anonymous_gets_public_metadata(self, app, dataset_with_uploaded_resource: Dict, entity: str,
                                            forwarded_for: str):
        headers = {'X-Forwarded-For': forwarded_for} if forwarded_for else {}

        response = app.get(_metadata_urls(dataset_with_uploaded_resource)[entity], headers=headers)

        assert response.status_code == 200
        assert response.json['id' if entity == 'resource' else 'name']

    @pytest.mark.parametrize('entity', ['dataset', 'resource'])
    def test_editor_gets_private_metadata(self, app, dataset_with_uploaded_resource: Dict, editor_headers: Dict,
                                          entity: str):
        _set_private(dataset_with_uploaded_resource['id'])

        response = app.get(_metadata_urls(dataset_with_uploaded_resource)[entity], headers=editor_headers)

        assert response.status_code == 200

    def test_editor_gets_edit_and_contact_forms(self, app, dataset_with_uploaded_resource: Dict,
                                                editor_headers: Dict):
        dataset_id = dataset_with_uploaded_resource['id']

        for endpoint in ('hdx_contribute.edit', 'hdx_dataset.contact_contributor'):
            response = app.get(h.url_for(endpoint, id=dataset_id), headers=editor_headers, follow_redirects=False)
            assert response.status_code == 200, endpoint

    def test_editor_can_delete(self, app, dataset_with_uploaded_resource: Dict, editor_headers: Dict):
        dataset_id = dataset_with_uploaded_resource['id']

        with mock.patch('ckanext.hdx_package.actions.delete.file_remove'):
            response = app.post(h.url_for('hdx_dataset.delete', id=dataset_id), headers=editor_headers,
                                follow_redirects=False)

        assert response.status_code == 302
        assert model.Package.get(dataset_id) is None
