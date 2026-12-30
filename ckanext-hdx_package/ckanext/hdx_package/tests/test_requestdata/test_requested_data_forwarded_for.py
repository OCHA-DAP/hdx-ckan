"""
Tests that the organization's Requested Data page, from ckanext-requestdata, doesn't take the acting user
from the X-Forwarded-For header.
"""

from typing import Dict, cast

import pytest

import ckan.model as model
import ckan.plugins.toolkit as tk
import ckan.tests.factories as factories
from ckan.types import Context

from ckanext.hdx_org_group.helpers.static_lists import ORGANIZATION_TYPE_LIST

_get_action = tk.get_action
h = tk.h

SYSADMIN = 'xff_sysadmin'
ORG_ADMIN = 'xff_org_admin'
ORG_ADMIN_EMAIL = 'xff_org_admin@test.org'
REQUESTER = 'xff_requester'
REQUESTER_EMAIL = 'xff_requester@test.org'
ORG_NAME = 'xff-org'
MESSAGE = 'Message for the organization admins only'
VISITOR_IP = '203.0.113.7'


def _context(username: str) -> Context:
    return cast(Context, {'model': model, 'session': model.Session, 'user': username})


def _headers(username: str) -> Dict[str, str]:
    token = factories.APIToken(user=username, expires_in=2, unit=60 * 60)['token']
    return {'Authorization': token, 'X-Forwarded-For': VISITOR_IP}


def _requested_data_url() -> str:
    return h.url_for('requestdata_organization_requests.requested_data', id=ORG_NAME)


@pytest.fixture()
def data_request() -> None:
    """A data request for a metadata-only dataset; the organization's admin is the maintainer."""
    factories.Sysadmin(name=SYSADMIN, email='xff_sysadmin@test.org')
    factories.User(name=ORG_ADMIN, email=ORG_ADMIN_EMAIL)
    factories.User(name=REQUESTER, email=REQUESTER_EMAIL)
    factories.Group(name='xff-location')
    factories.Organization(
        name=ORG_NAME,
        hdx_org_type=ORGANIZATION_TYPE_LIST[0][1],
        org_url='https://hdx.hdxtest.org/',
        users=[{'name': ORG_ADMIN, 'capacity': 'admin'}]
    )
    dataset = _get_action('package_create')(_context(SYSADMIN), {
        'package_creator': 'test function',
        'private': False,
        'dataset_date': '[1960-01-01 TO 2012-12-31]',
        'caveats': 'These are the caveats',
        'license_id': 'hdx-other',
        'license_other': 'TEST OTHER LICENSE',
        'methodology': 'This is a test methodology',
        'dataset_source': 'Test data',
        'name': 'xff-metadata-only-dataset',
        'title': 'Metadata only dataset',
        'notes': 'This is a test dataset',
        'groups': [{'name': 'xff-location'}],
        'owner_org': ORG_NAME,
        'maintainer': ORG_ADMIN,
        'is_requestdata_type': True,
        'file_types': ['csv'],
        'field_names': ['field1', 'field2'],
    })
    _get_action('requestdata_request_create')(_context(REQUESTER), {
        'package_id': dataset['id'],
        'sender_name': 'Requester Name',
        'message_content': MESSAGE,
        'organization': ORG_NAME,
        'email_address': REQUESTER_EMAIL,
        'sender_country': 'Romania',
        'sender_organization_id': ORG_NAME,
        'sender_organization_type': 'Military',
        'sender_intend': 'Research Purposes',
    })


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index', 'data_request')
class TestForwardedForIsNotAnIdentity(object):
    """Anonymous visitors must not get the rights of the account they name in X-Forwarded-For."""

    @pytest.mark.parametrize('identity', [SYSADMIN, ORG_ADMIN, ORG_ADMIN_EMAIL])
    def test_data_requests_are_not_shown(self, app, identity: str):
        response = app.get(_requested_data_url(), headers={'X-Forwarded-For': identity})

        assert response.status_code == 403
        assert MESSAGE not in response.body
        assert REQUESTER_EMAIL not in response.body


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index', 'data_request')
class TestLegitimateRequestsBehindAProxy(object):

    @pytest.mark.parametrize('username', [SYSADMIN, ORG_ADMIN])
    def test_admins_see_data_requests(self, app, username: str):
        response = app.get(_requested_data_url(), headers=_headers(username))

        assert response.status_code == 200
        assert MESSAGE in response.body
        assert REQUESTER_EMAIL in response.body

    def test_other_visitors_are_refused(self, app):
        for headers in ({}, {'X-Forwarded-For': VISITOR_IP}, _headers(REQUESTER)):
            response = app.get(_requested_data_url(), headers=headers)

            assert response.status_code == 403
            assert MESSAGE not in response.body
