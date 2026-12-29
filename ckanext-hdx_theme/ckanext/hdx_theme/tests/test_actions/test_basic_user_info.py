"""
Tests who can see an account's email in hdx_basic_user_info. The rule is the one from core's user_show:
only the account's owner and sysadmins.
"""

from typing import Optional

import pytest

import ckan.model as model
import ckan.tests.factories as factories

from ckanext.hdx_org_group.helpers.static_lists import ORGANIZATION_TYPE_LIST
from ckanext.hdx_theme.tests.conftest import (  # noqa: F401
    hdx_clean_db, hdx_with_plugins, keep_db_tables_on_clean, migrate_hdx_users
)

SYSADMIN = 'info_sysadmin'
ORG_ADMIN = 'info_org_admin'
MEMBER = 'info_member'
OUTSIDER = 'info_outsider'

PUBLIC_FIELDS = {'id', 'name', 'display_name', 'created', 'email_hash', 'ds_num', 'org_num', 'grp_num'}


def _email(username: str) -> str:
    return username + '@hdx.hdxtest.org'


def _basic_user_info(app, requester: Optional[str], user_ref: str):
    headers = {}
    if requester:
        headers['Authorization'] = factories.APIToken(user=requester, expires_in=2, unit=60 * 60)['token']
    return app.post('/api/3/action/hdx_basic_user_info', json={'id': user_ref}, headers=headers)


@pytest.fixture()
def accounts() -> None:
    factories.Sysadmin(name=SYSADMIN, email=_email(SYSADMIN))
    for username in (ORG_ADMIN, MEMBER, OUTSIDER):
        factories.User(name=username, email=_email(username), fullname='Name of ' + username)
    factories.Organization(
        name='info-org',
        hdx_org_type=ORGANIZATION_TYPE_LIST[0][1],
        org_url='https://hdx.hdxtest.org/',
        users=[{'name': ORG_ADMIN, 'capacity': 'admin'}, {'name': MEMBER, 'capacity': 'member'}]
    )


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index', 'accounts')
class TestBasicUserInfoEmail(object):

    @pytest.mark.parametrize('requester, username', [
        (OUTSIDER, MEMBER),
        (OUTSIDER, ORG_ADMIN),
        (OUTSIDER, SYSADMIN),
        (MEMBER, ORG_ADMIN),
        (ORG_ADMIN, MEMBER),
    ])
    @pytest.mark.parametrize('ref', ['name', 'id'])
    def test_other_users_email_is_not_returned(self, app, requester: str, username: str, ref: str):
        user_ref = getattr(model.User.get(username), ref)

        response = _basic_user_info(app, requester, user_ref)

        assert response.status_code == 200
        assert _email(username) not in response.body
        assert 'email' not in response.json['result']

    def test_other_fields_are_still_returned(self, app):
        result = _basic_user_info(app, OUTSIDER, model.User.get(MEMBER).id).json['result']

        assert PUBLIC_FIELDS <= set(result)
        assert result['name'] == MEMBER
        assert result['display_name'] == 'Name of ' + MEMBER
        assert result['org_num'] == 1

    @pytest.mark.parametrize('ref', ['name', 'id', 'email'])
    def test_own_email_is_returned(self, app, ref: str):
        user_ref = getattr(model.User.get(MEMBER), ref)

        result = _basic_user_info(app, MEMBER, user_ref).json['result']

        assert result['email'] == _email(MEMBER)

    def test_sysadmin_gets_any_email(self, app):
        result = _basic_user_info(app, SYSADMIN, MEMBER).json['result']

        assert result['email'] == _email(MEMBER)

    def test_anonymous_is_refused(self, app):
        response = _basic_user_info(app, None, MEMBER)

        assert response.status_code == 403
        assert _email(MEMBER) not in response.body
