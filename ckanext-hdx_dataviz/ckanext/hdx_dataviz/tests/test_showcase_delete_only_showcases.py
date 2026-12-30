"""
Tests that deleting a showcase can't delete a dataset.
They are here, and not in ckanext-showcase, because hdx_dataviz decides who can manage showcases.
"""

from typing import Dict, Optional, cast

import pytest

import ckan.model as model
import ckan.plugins.toolkit as tk
import ckan.tests.factories as factories
from ckan.types import Context

from ckanext.hdx_dataviz.tests import generate_test_showcase, USER, SYSADMIN, ORG, LOCATION
from ckanext.showcase.model import ShowcasePackageAssociation

_get_action = tk.get_action
_url_for = tk.url_for

OTHER_USER = 'other_user'
OTHER_ORG = 'other_org_name'


@pytest.fixture()
def other_org(setup_user_data) -> None:
    """An organization in which USER, who is an editor in ORG, has no role."""
    factories.User(name=OTHER_USER, email='other_user@hdx.hdxtest.org')
    factories.Organization(name=OTHER_ORG, title='OTHER ORG', hdx_org_type='donor', org_url='https://hdx.hdxtest.org/',
                           users=[{'name': OTHER_USER, 'capacity': 'editor'}])


def _create_dataset(owner_org: str, maintainer: str, private: bool = False) -> Dict:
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
        'name': 'delete-test-dataset',
        'title': 'Title of delete-test-dataset',
        'notes': 'This is a test dataset',
        'groups': [{'name': LOCATION}],
        'owner_org': owner_org,
        'data_update_frequency': '30',
        'maintainer': maintainer,
        'resources': [{'url': 'https://hdx.hdxtest.org/test.csv', 'url_type': 'api', 'resource_type': 'api',
                       'format': 'CSV', 'name': 'test.csv'}],
    })


def _delete_showcase(app, page: str, username: str, package_id: str, extra_data: Optional[Dict] = None):
    """Send the request that deletes a showcase, through the API or through the site's page."""
    headers = {'Authorization': factories.APIToken(user=username, expires_in=2, unit=60 * 60)['token']}
    if page == 'api':
        return app.post('/api/action/ckanext_showcase_delete', json=dict(extra_data or {}, id=package_id),
                        headers=headers)
    return app.post(_url_for('showcase_blueprint.delete', id=package_id), data=extra_data or {}, headers=headers,
                    follow_redirects=False)


def _exists(package_dict: Dict) -> bool:
    model.Session.remove()
    return model.Package.get(package_dict['id']) is not None


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index', 'other_org')
class TestDatasetsAreNotDeleted(object):

    @pytest.mark.parametrize('private', [False, True], ids=['public', 'private'])
    @pytest.mark.parametrize('page', ['api', 'site'])
    def test_dataset_of_another_organization(self, app, page: str, private: bool):
        dataset = _create_dataset(OTHER_ORG, OTHER_USER, private)

        response = _delete_showcase(app, page, USER, dataset['id'])

        assert _exists(dataset)
        assert response.status_code == 404

    @pytest.mark.parametrize('key, extra_data', [('name', {}), ('id', {'type': 'showcase'})],
                             ids=['by_name', 'type_in_the_request'])
    def test_other_ways_to_name_the_dataset(self, app, key: str, extra_data: Dict):
        dataset = _create_dataset(OTHER_ORG, OTHER_USER)

        response = _delete_showcase(app, 'api', USER, dataset[key], extra_data)

        assert _exists(dataset)
        assert response.status_code == 404

    @pytest.mark.parametrize('username', [USER, SYSADMIN])
    def test_dataset_that_the_user_can_manage(self, app, username: str):
        dataset = _create_dataset(ORG, USER)

        response = _delete_showcase(app, 'api', username, dataset['id'])

        assert _exists(dataset)
        assert response.status_code == 404


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index')
class TestShowcasesAreStillDeleted(object):

    @pytest.mark.parametrize('username', [USER, SYSADMIN])
    @pytest.mark.parametrize('page, key, status_code', [('api', 'id', 200), ('api', 'name', 200), ('site', 'name', 302)])
    def test_showcase(self, app, setup_user_data, page: str, key: str, status_code: int, username: str):
        # created by an editor: editors are not allowed to delete the showcases saved by a sysadmin
        showcase = generate_test_showcase(USER, 'delete-test-showcase', False)
        dataset = _create_dataset(ORG, USER)
        ShowcasePackageAssociation.create(package_id=dataset['id'], showcase_id=showcase['id'])

        response = _delete_showcase(app, page, username, showcase[key])

        assert response.status_code == status_code
        assert not _exists(showcase)
        assert not ShowcasePackageAssociation.exists(package_id=dataset['id'], showcase_id=showcase['id'])
        assert _exists(dataset)

    @pytest.mark.parametrize('page', ['api', 'site'])
    def test_unknown_id(self, app, setup_user_data, page: str):
        assert _delete_showcase(app, page, SYSADMIN, 'no-such-showcase').status_code == 404
