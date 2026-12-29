"""
Tests that the membership request pages don't take the acting user from the X-Forwarded-For header.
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

SYSADMIN = 'xff_sysadmin'
ORG_ADMIN = 'xff_org_admin'
REQUESTER = 'xff_requester'
ORG_NAME = 'xff-org'
VISITOR_IP = '203.0.113.7'


@pytest.fixture()
def pending_request() -> Dict:
    factories.Sysadmin(name=SYSADMIN, email='xff_sysadmin@test.org')
    factories.User(name=ORG_ADMIN, email='xff_org_admin@test.org')
    factories.User(name=REQUESTER, email='xff_requester@test.org')
    factories.Organization(
        name=ORG_NAME,
        hdx_org_type=ORGANIZATION_TYPE_LIST[0][1],
        org_url='https://hdx.hdxtest.org/',
        users=[{'name': ORG_ADMIN, 'capacity': 'admin'}]
    )
    with mock.patch('ckanext.ytp.request.logic.hdx_mailer'):
        return _get_action('member_request_create')(
            {'model': model, 'session': model.Session, 'user': REQUESTER},
            {'group': ORG_NAME, 'role': 'editor'})


def _member_state(member_id: str) -> str:
    model.Session.rollback()
    return model.Session.query(model.Member).get(member_id).state


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index')
class TestForwardedForIsNotAnIdentity:

    @pytest.mark.parametrize('identity', [SYSADMIN, ORG_ADMIN, 'xff_org_admin@test.org'])
    def test_requests_are_not_listed(self, app, pending_request: Dict, identity: str):
        with mock.patch('ckanext.ytp.request.view.render', return_value='') as mock_render:
            response = app.get('/member-request/list', headers={'X-Forwarded-For': identity})

        mock_render.assert_not_called()
        assert response.status_code == 403

    @pytest.mark.parametrize('identity', [SYSADMIN, ORG_ADMIN, 'xff_org_admin@test.org'])
    @pytest.mark.parametrize('action', ['approve', 'reject'])
    def test_request_is_not_processed(self, app, pending_request: Dict, action: str, identity: str):
        with mock.patch('ckanext.ytp.request.logic.hdx_mailer'):
            response = app.get(f'/member-request/{action}/{pending_request["id"]}',
                               headers={'X-Forwarded-For': identity})

        assert _member_state(pending_request['id']) == 'pending'
        assert response.status_code == 403


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index')
class TestOrgAdminBehindAProxy:

    @pytest.fixture()
    def admin_headers(self, pending_request: Dict) -> Dict[str, str]:
        token = factories.APIToken(user=ORG_ADMIN, expires_in=2, unit=60 * 60)['token']
        return {'Authorization': token, 'X-Forwarded-For': VISITOR_IP}

    def test_requests_are_listed(self, app, pending_request: Dict, admin_headers: Dict):
        with mock.patch('ckanext.ytp.request.view.render', return_value='') as mock_render:
            app.get('/member-request/list', headers=admin_headers)

        listed = mock_render.call_args.kwargs['extra_vars']['member_requests']
        assert [member_request['id'] for member_request in listed] == [pending_request['id']]

    @pytest.mark.parametrize('action, state', [('approve', 'active'), ('reject', 'deleted')])
    def test_request_is_processed(self, app, pending_request: Dict, admin_headers: Dict, action: str, state: str):
        # only the saved state is checked: the view's redirect after saving is a separate matter
        with mock.patch('ckanext.ytp.request.logic.hdx_mailer'):
            app.get(f'/member-request/{action}/{pending_request["id"]}', headers=admin_headers)

        assert _member_state(pending_request['id']) == state
