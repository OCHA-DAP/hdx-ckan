"""
Tests that the value used to look up an account in hdx_basic_user_info can't change the counting queries.
The lookup accepts emails, and valid emails can have apostrophes.
"""

from typing import Callable, Dict, cast

import pytest

import ckan.model as model
import ckan.plugins.toolkit as tk
import ckan.tests.factories as factories
from ckan.types import Context

import ckanext.hdx_theme.helpers.counting_actions as counting
from ckanext.hdx_theme.tests.conftest import STANDARD_USER, SYSADMIN_USER

_get_action = tk.get_action

VISITOR = 'counts_visitor'
APOSTROPHE_EMAIL = "o'brien@hdx.hdxtest.org"
# a valid email, which is always true when it's pasted between the quotes of a condition
CONDITION_EMAIL = "a'or'a'!='@hdx.hdxtest.org"


@pytest.fixture()
def private_dataset(dataset_with_uploaded_resource: Dict) -> Dict:
    """A private dataset of the sysadmin; the standard user is in its organization and in a location."""
    context = cast(Context, {'model': model, 'session': model.Session, 'user': SYSADMIN_USER})
    _get_action('package_patch')(context, {'id': dataset_with_uploaded_resource['id'], 'private': True})
    factories.Group(name='counts-location', users=[{'name': STANDARD_USER, 'capacity': 'member'}])
    return dataset_with_uploaded_resource


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index', 'private_dataset')
class TestUserCounts(object):

    @pytest.mark.parametrize('email', [APOSTROPHE_EMAIL, CONDITION_EMAIL])
    def test_lookup_by_email_counts_nothing_of_others(self, app, email: str):
        factories.User(name=VISITOR, email=email)
        token = factories.APIToken(user=VISITOR, expires_in=2, unit=60 * 60)['token']

        response = app.post('/api/3/action/hdx_basic_user_info', json={'id': email},
                            headers={'Authorization': token})

        assert response.status_code == 200
        result = response.json['result']
        assert result['name'] == VISITOR
        assert (result['ds_num'], result['org_num'], result['grp_num']) == (0, 0, 0)

    @pytest.mark.parametrize('count', [counting.count_user_datasets, counting.count_user_orgs,
                                       counting.count_user_grps])
    @pytest.mark.parametrize('value', [APOSTROPHE_EMAIL, CONDITION_EMAIL])
    def test_value_is_not_part_of_the_query(self, count: Callable[[str], int], value: str):
        assert count(value) == 0

    @pytest.mark.parametrize('count, username', [
        (counting.count_user_datasets, SYSADMIN_USER),
        (counting.count_user_orgs, STANDARD_USER),
        (counting.count_user_grps, STANDARD_USER),
    ])
    def test_counts_by_user_id(self, count: Callable[[str], int], username: str):
        assert count(model.User.get(username).id) == 1
