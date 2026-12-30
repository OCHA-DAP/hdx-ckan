"""
Tests that opening a link can't change an organization membership or a membership request.
Browsers send the session cookie when a link is opened, and CSRF protection doesn't cover GET requests.
"""

from typing import Dict
from unittest import mock

import pytest

import ckan.model as model
import ckan.plugins.toolkit as tk
import ckan.tests.factories as factories

from ckanext.hdx_org_group.helpers.static_lists import ORGANIZATION_TYPE_LIST
from ckanext.hdx_theme.tests.conftest import (  # noqa: F401
    hdx_clean_db, hdx_with_plugins, keep_db_tables_on_clean, migrate_hdx_users
)

_get_action = tk.get_action

SYSADMIN = 'get_sysadmin'
ORG_ADMIN = 'get_org_admin'
ORG_MEMBER = 'get_org_member'
REQUESTER = 'get_requester'
ORG_NAME = 'get-org'


@pytest.fixture()
def organization() -> Dict:
    factories.Sysadmin(name=SYSADMIN, email='get_sysadmin@test.org')
    for name in (ORG_ADMIN, ORG_MEMBER, REQUESTER):
        factories.User(name=name, email=f'{name}@test.org')
    return factories.Organization(
        name=ORG_NAME,
        hdx_org_type=ORGANIZATION_TYPE_LIST[0][1],
        org_url='https://hdx.hdxtest.org/',
        users=[{'name': ORG_ADMIN, 'capacity': 'admin'}, {'name': ORG_MEMBER, 'capacity': 'member'}]
    )


@pytest.fixture()
def pending_request(organization: Dict) -> Dict:
    with mock.patch('ckanext.ytp.request.logic.hdx_mailer'):
        return _get_action('member_request_create')(
            {'model': model, 'session': model.Session, 'user': REQUESTER},
            {'group': ORG_NAME, 'role': 'admin'})


def _auth_headers(username: str) -> Dict[str, str]:
    token = factories.APIToken(user=username, expires_in=2, unit=60 * 60)['token']
    return {'Authorization': token}


def _membership(username: str, org_id: str) -> model.Member:
    model.Session.rollback()
    return model.Session.query(model.Member).filter_by(
        table_name='user', table_id=model.User.get(username).id, group_id=org_id).one()


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index')
class TestLinksDontChangeMemberships:

    @pytest.mark.parametrize('username', [ORG_ADMIN, SYSADMIN])
    @pytest.mark.parametrize('path', [
        'approve/{id}', 'reject/{id}', 'process?member_id={id}&approve=true', 'process?member_id={id}&approve=false'
    ])
    def test_admin_does_not_process_a_request(self, app, organization: Dict, pending_request: Dict, path: str,
                                              username: str):
        with mock.patch('ckanext.ytp.request.logic.hdx_mailer'):
            response = app.get('/member-request/' + path.format(id=pending_request['id']),
                               headers=_auth_headers(username))

        assert _membership(REQUESTER, organization['id']).state == 'pending'
        assert response.status_code == 404

    def test_user_does_not_cancel_their_request(self, app, organization: Dict, pending_request: Dict):
        with mock.patch('ckanext.ytp.request.logic.hdx_mailer'):
            response = app.get(f'/member-request/cancel/{pending_request["id"]}', headers=_auth_headers(REQUESTER))

        assert _membership(REQUESTER, organization['id']).state == 'pending'
        assert response.status_code == 404

    @pytest.mark.parametrize('username', [ORG_ADMIN, ORG_MEMBER])
    def test_member_does_not_leave_the_organization(self, app, organization: Dict, username: str):
        with mock.patch('ckanext.ytp.request.logic.hdx_mailer'):
            response = app.get(f'/member-request/membership-cancel/{organization["id"]}',
                               headers=_auth_headers(username))

        assert _membership(username, organization['id']).state == 'active'
        assert response.status_code == 404


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index')
class TestMembersPageRequests:
    """ The members page processes the requests with the API action """

    @pytest.mark.parametrize('payload, state, role', [
        ({'approve': True, 'role': 'editor'}, 'active', 'editor'),
        ({'approve': False}, 'deleted', 'admin'),
    ])
    def test_admin_processes_a_request(self, app, organization: Dict, pending_request: Dict, payload: Dict, state: str,
                                       role: str):
        with mock.patch('ckanext.ytp.request.logic.hdx_mailer'):
            response = app.post('/api/action/member_request_process', json={'member': pending_request['id'], **payload},
                                headers=_auth_headers(ORG_ADMIN))

        assert response.status_code == 200
        membership = _membership(REQUESTER, organization['id'])
        assert (membership.state, membership.capacity) == (state, role)

    def test_api_action_refuses_get(self, app, organization: Dict, pending_request: Dict):
        response = app.get(f'/api/action/member_request_process?member={pending_request["id"]}&approve=true',
                           headers=_auth_headers(ORG_ADMIN))

        assert response.status_code == 400
        assert _membership(REQUESTER, organization['id']).state == 'pending'
