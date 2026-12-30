"""
Tests that all the organization's admins get the messages about added and removed members, also when the
member is added or removed by an admin who can't see the other admins' emails.
"""

from typing import Dict, List
from unittest import mock

import pytest

import ckan.plugins.toolkit as tk
import ckan.tests.factories as factories

_url_for = tk.url_for

ORG = 'member-emails-org'
ACTING_ADMIN = 'emails_acting_admin'
OTHER_ADMIN = 'emails_other_admin'
MEMBER = 'emails_member'
NEW_MEMBER = 'emails_new_member'


@pytest.fixture()
def accounts() -> None:
    for username in (ACTING_ADMIN, OTHER_ADMIN, MEMBER, NEW_MEMBER):
        factories.User(name=username, email=username + '@hdx.hdxtest.org', fullname='Name of ' + username)
    factories.Organization(
        name=ORG,
        title='Member emails org',
        users=[
            {'name': ACTING_ADMIN, 'capacity': 'admin'},
            {'name': OTHER_ADMIN, 'capacity': 'admin'},
            {'name': MEMBER, 'capacity': 'member'},
        ],
        hdx_org_type='donor',
        org_url='https://hdx.hdxtest.org/'
    )


def _recipients(mail_recipient: mock.Mock, snippet: str) -> List[Dict[str, str]]:
    calls = [call for call in mail_recipient.call_args_list if call.kwargs['snippet'] == 'email/content/' + snippet]
    assert len(calls) == 1
    return sorted(calls[0].args[0], key=lambda recipient: recipient['email'])


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index', 'accounts')
class TestMemberEmailsToAdmins(object):

    EXPECTED_ADMINS = [
        {'display_name': 'Name of ' + username, 'email': username + '@hdx.hdxtest.org'}
        for username in (ACTING_ADMIN, OTHER_ADMIN)
    ]

    @pytest.mark.parametrize('endpoint, data, snippet', [
        ('member_delete', {'user': MEMBER}, 'membership_removal_to_admins.html'),
        ('member_new', {'username': NEW_MEMBER, 'role': 'editor'}, 'membership_confirmation_to_admins.html'),
        ('bulk_member_new', {'emails': NEW_MEMBER, 'role': 'editor'}, 'membership_confirmation_to_admins.html'),
    ])
    def test_all_admins_are_notified(self, app, endpoint: str, data: Dict, snippet: str):
        token = factories.APIToken(user=ACTING_ADMIN, expires_in=2, unit=60 * 60)['token']

        with mock.patch('ckanext.hdx_org_group.views.members.hdx_mailer.mail_recipient') as mail_recipient:
            app.post(_url_for('hdx_members.' + endpoint, id=ORG), data=data, headers={'Authorization': token},
                     follow_redirects=False)

        assert _recipients(mail_recipient, snippet) == self.EXPECTED_ADMINS
