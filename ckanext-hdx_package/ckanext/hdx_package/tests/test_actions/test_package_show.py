'''
Created on Jun 20, 2018

@author: danmihaila
'''

import json
import logging as logging

import mock
import pytest

import ckan.lib.search as search
import ckan.model as model
import ckan.plugins.toolkit as tk
import ckan.tests.factories as factories

import ckanext.hdx_theme.tests.hdx_test_with_inds_and_orgs as hdx_test_with_inds_and_orgs
from ckanext.hdx_users.helpers.permissions import Permissions

log = logging.getLogger(__name__)


_get_action = tk.get_action

HIDDEN_FIELDS_DATASET = 'dataset_with_hidden_resource_fields'
HIDDEN_FIELDS_EDITOR = 'hidden_fields_editor'
HIDDEN_FIELDS_PLAIN_USER = 'hidden_fields_plain_user'
HIDDEN_FIELDS_SDD_MANAGER = 'hidden_fields_sdd_manager'
HIDDEN_FIELDS_MEMBER = 'hidden_fields_member'
QUARANTINED_URL = 'https://quarantine.example.org/markerquarantinedfile.csv'
MAINTAINER_EMAIL = 'markermaintainer@maintainer.example.org'
SDD_REPORT = 'markersddreport'
SENSITIVE = 'sensitive-pd-and-non-pd'
QA_HAPI_REPORT = 'markerqahapireport'
DATA_DICTIONARY_MARKER = 'markerdatadictionary'
HIDDEN_MARKERS = ['markerquarantinedfile', 'markermaintainer', SDD_REPORT, SENSITIVE, QA_HAPI_REPORT,
                  DATA_DICTIONARY_MARKER]
EDITED_SENSITIVE = 'not-sensitive'
EDITED_SDD_REPORT = 'markereditedreport'
EDITED_NOTES = 'Notes edited through the form'
EDITED_DESCRIPTION = 'Description edited through the form'
UPLOAD_FILE_NAME = 'markeruploadfile.csv'

SEARCH_BY_NAME = {'q': '*:*', 'fq': 'name:' + HIDDEN_FIELDS_DATASET}
SEARCH_COLLAPSED_BY_ORG = {
    'q': '*:*',
    'fq': 'organization:hdx-test-org',
    'fq_list': ['{!collapse field=organization nullPolicy=expand sort="metadata_modified asc"} '],
    'expand': 'true',
    'expand.rows': 50,
}
SEARCH_VARIANTS = {
    'default': dict(SEARCH_BY_NAME),
    'default_schema': dict(SEARCH_BY_NAME, use_default_schema=True),
    'fl_data_dict': dict(SEARCH_BY_NAME, fl='data_dict'),
    'fl_validated_data_dict': dict(SEARCH_BY_NAME, fl='validated_data_dict'),
    'fl_alias': dict(SEARCH_BY_NAME, fl='x:maintainer_email'),
    'fl_glob': dict(SEARCH_BY_NAME, fl='*'),
    'fl_res_url': dict(SEARCH_BY_NAME, fl='res_url'),
    'facet_res_url': dict(SEARCH_BY_NAME, **{'facet.field': ['res_url']}),
    'facet_maintainer_email': dict(SEARCH_BY_NAME, **{'facet.field': ['maintainer_email']}),
    'collapse_expand': dict(SEARCH_COLLAPSED_BY_ORG),
}
FILTER_VARIANTS = {
    'fq_maintainer_email': {'q': '*:*', 'fq': 'maintainer_email:markermaintainer*'},
    'fq_res_url': {'q': '*:*', 'fq': 'res_url:"{}"'.format(QUARANTINED_URL)},
    'fq_urls': {'q': '*:*', 'fq': 'urls:*markerquarantinedfile*'},
}
RESOURCE_SEARCH_BY_NAME = {'query': 'name:Resource with hidden fields'}
SDD_QA_MARKERS = [SDD_REPORT, SENSITIVE, QA_HAPI_REPORT]
ACTIVITY_VARIANTS = {
    'package_activity_list': ('package_activity_list', {'id': HIDDEN_FIELDS_DATASET}),
    'organization_activity_list': ('organization_activity_list', {'id': 'hdx-test-org'}),
    'group_activity_list': ('group_activity_list', {'id': 'roger'}),
    'recently_changed_packages_activity_list': ('recently_changed_packages_activity_list', {}),
    'user_activity_list': ('user_activity_list', {'id': 'testsysadmin'}),
    'dashboard_activity_list': ('dashboard_activity_list', {}),
    'activity_show': ('activity_show', {'include_data': False}),
    'activity_data_show': ('activity_data_show', {}),
    'activity_data_show_package': ('activity_data_show', {'object_type': 'package'}),
    'activity_diff': ('activity_diff', {'object_type': 'package'}),
    'activity_diff_html': ('activity_diff', {'object_type': 'package', 'diff_type': 'html'}),
    'activity_diff_actor': ('activity_diff', {'object_type': 'actor'}),
}
CONTRIBUTE_EDIT_VARIANTS = {
    'with-sdd-edits': {'sensitive': EDITED_SENSITIVE, 'sdd_report': EDITED_SDD_REPORT},
    'without-sdd-fields': {},
}


def _context(user=None):
    context = {'model': model, 'session': model.Session}
    if user:
        context['user'] = user
    return context


def _search_or_none(user, data_dict):
    try:
        return _get_action('package_search')(_context(user), dict(data_dict))
    except (search.SearchError, tk.ValidationError):
        return None


def _activity_call_or_none(user, variant):
    action_name, data_dict = ACTIVITY_VARIANTS[variant]
    data_dict = dict(data_dict)
    if action_name.startswith('activity_'):
        data_dict['id'] = _get_action('package_activity_list')(
            _context('testsysadmin'), {'id': HIDDEN_FIELDS_DATASET})[0]['id']
    try:
        return _get_action(action_name)(_context(user), data_dict)
    except tk.NotAuthorized:
        return None


def _create_dataset_with_sdd_fields(name, title=None, resource=None):
    dataset_dict = _get_action('package_create')(_context('testsysadmin'), {
        'package_creator': 'test function',
        'private': False,
        'dataset_date': '[1960-01-01 TO 2012-12-31]',
        'caveats': 'These are the caveats',
        'license_other': 'TEST OTHER LICENSE',
        'methodology': 'This is a test methodology',
        'dataset_source': 'World Bank',
        'license_id': 'hdx-other',
        'name': name,
        'notes': 'This is a dataset with SDD fields',
        'title': title or name,
        'groups': [{'name': 'roger'}],
        'owner_org': 'hdx-test-org',
        'resources': [resource or {
            'url': 'https://example.org/sdd-file.csv',
            'resource_type': 'api',
            'format': 'CSV',
            'name': 'Resource with SDD fields',
        }],
    })
    resource_id = dataset_dict['resources'][0]['id']
    _get_action('resource_patch')(_context('testsysadmin'), {
        'id': resource_id,
        'sdd_report': SDD_REPORT,
        'sensitive': SENSITIVE,
    })
    return dataset_dict['id'], resource_id


def _stored_dataset(dataset_id):
    return _get_action('package_show')(dict(_context('testsysadmin'), use_cache=False), {'id': dataset_id})


def _token(user):
    return factories.APIToken(user=user, expires_in=2, unit=60 * 60)['token']


def _contribute_edit(app, user, name, dataset_id, resource_id, resource_fields):
    params = {
        'save': 'update-dataset-json',
        'id': dataset_id,
        'private': 'false',
        'title': name,
        'name': name,
        'notes': EDITED_NOTES,
        'subnational': 1,
        'dataset_source': 'World Bank',
        'owner_org': 'hdx-test-org',
        'locations': 'roger',
        'maintainer': 'testsysadmin',
        'license_id': 'cc-by',
        'methodology': 'Census',
        'data_update_frequency': -1,
        'dataset_date': '[1960-01-01 TO 2012-12-31]',
        'resources__0__id': resource_id,
        'resources__0__position': 0,
        'resources__0__url': 'https://example.org/sdd-file.csv',
        'resources__0__format': 'CSV',
        'resources__0__url_type': 'api',
        'resources__0__resource_type': 'api',
        'resources__0__name': 'Resource with SDD fields',
    }
    for field_name, value in resource_fields.items():
        params['resources__0__' + field_name] = value
    app.post('/contribute/edit/{}'.format(dataset_id), params=params, headers={'Authorization': _token(user)})


class TestHDXPackageShow(hdx_test_with_inds_and_orgs.HDXWithIndsAndOrgsTest):

    @classmethod
    def setup_class(cls):
        cls.USERS_USED_IN_TEST.append('johndoe1')
        super(TestHDXPackageShow, cls).setup_class()

    @classmethod
    def _create_test_data(cls):
        super(TestHDXPackageShow, cls)._create_test_data(create_datasets=True, create_members=True)
        cls._create_dataset_with_hidden_resource_fields()

    @classmethod
    @mock.patch('ckanext.hdx_package.actions.patch.tag_s3_version_by_resource_id')
    def _create_dataset_with_hidden_resource_fields(cls, tag_s3_mock):
        factories.User(name=HIDDEN_FIELDS_EDITOR, email='hidden_fields_editor@example.org')
        factories.User(name=HIDDEN_FIELDS_PLAIN_USER, email='hidden_fields_plain_user@example.org')
        _get_action('organization_member_create')(
            _context('testsysadmin'), {'id': 'hdx-test-org', 'username': HIDDEN_FIELDS_EDITOR, 'role': 'editor'})
        factories.User(name=HIDDEN_FIELDS_SDD_MANAGER, email='hidden_fields_sdd_manager@example.org')
        _get_action('organization_member_create')(
            _context('testsysadmin'), {'id': 'hdx-test-org', 'username': HIDDEN_FIELDS_SDD_MANAGER, 'role': 'editor'})
        Permissions(HIDDEN_FIELDS_SDD_MANAGER).set_permissions(_context('testsysadmin'),
                                                               [Permissions.PERMISSION_MANAGE_SDD_REPORT])
        factories.User(name=HIDDEN_FIELDS_MEMBER, email='hidden_fields_member@example.org')
        _get_action('organization_member_create')(
            _context('testsysadmin'), {'id': 'hdx-test-org', 'username': HIDDEN_FIELDS_MEMBER, 'role': 'member'})

        dataset_id, resource_id = _create_dataset_with_sdd_fields(
            HIDDEN_FIELDS_DATASET, 'Dataset with hidden resource fields', {
                'url': QUARANTINED_URL,
                'resource_type': 'api',
                'format': 'CSV',
                'name': 'Resource with hidden fields',
            })

        _get_action('resource_patch')(_context('testsysadmin'), {
            'id': resource_id,
            'qa_hapi_report': QA_HAPI_REPORT,
            'hdx_data_dictionary': json.dumps([
                {'field': 'col', 'label': 'Column', 'description': DATA_DICTIONARY_MARKER},
            ]),
        })
        _get_action('hdx_qa_resource_patch')(_context('testsysadmin'), {'id': resource_id, 'in_quarantine': True})
        cls.app.post('/api/action/package_patch', json={'id': dataset_id, 'maintainer_email': MAINTAINER_EMAIL},
                     headers={'Authorization': cls.testsysadmin_token})
        search.rebuild(package_id=dataset_id)
        _get_action('follow_dataset')(_context(HIDDEN_FIELDS_PLAIN_USER), {'id': dataset_id})

    def test_hdx_access_to_private_resource(self):

        context = {'model': model, 'session': model.Session, 'user': 'testsysadmin'}
        result = _get_action('package_show')(context, {'id': 'test_dataset_1'})
        assert 'maintainer_email' in result

        context = {'model': model, 'session': model.Session, 'user': 'johndoe1'}
        result = _get_action('package_show')(context, {'id': 'test_dataset_1'})
        assert 'maintainer_email' in result

        context = {'model': model, 'session': model.Session}
        result = _get_action('package_show')(context, {'id': 'test_dataset_1'})
        assert 'maintainer_email' not in result

        context = {'model': model, 'session': model.Session, 'user': 'testsysadmin'}
        result = _get_action('package_search')(context, {'q': '*:*', 'fq': 'name:test_dataset_1'})
        for dataset in result['results']:
            assert 'maintainer_email' not in dataset

    @pytest.mark.parametrize('user', [None, HIDDEN_FIELDS_PLAIN_USER, HIDDEN_FIELDS_MEMBER])
    @pytest.mark.parametrize('variant', sorted(SEARCH_VARIANTS))
    def test_package_search_returns_no_field_package_show_hides(self, user, variant):
        result = _search_or_none(user, SEARCH_VARIANTS[variant])
        if result is not None:
            result_json = json.dumps(result, default=str)
            for marker in HIDDEN_MARKERS:
                assert marker not in result_json

    @pytest.mark.parametrize('user', [None, HIDDEN_FIELDS_PLAIN_USER])
    @pytest.mark.parametrize('variant', sorted(FILTER_VARIANTS))
    def test_package_search_cannot_filter_on_field_package_show_hides(self, user, variant):
        result = _search_or_none(user, FILTER_VARIANTS[variant])
        if result is not None:
            assert result['count'] == 0

    def test_package_search_keeps_hidden_resource_fields_for_sysadmin(self):
        result = _get_action('package_search')(_context('testsysadmin'), dict(SEARCH_BY_NAME))
        resource = result['results'][0]['resources'][0]
        assert resource['url'] == QUARANTINED_URL
        assert resource['sdd_report'] == SDD_REPORT
        assert resource['sensitive'] == SENSITIVE
        assert resource['qa_hapi_report'] == QA_HAPI_REPORT
        assert DATA_DICTIONARY_MARKER in json.dumps(resource['hdx_data_dictionary'])

    def test_package_search_keeps_quarantined_url_for_org_editor(self):
        result = _get_action('package_search')(_context(HIDDEN_FIELDS_EDITOR), dict(SEARCH_BY_NAME))
        assert result['results'][0]['resources'][0]['url'] == QUARANTINED_URL

    def test_package_show_keeps_hidden_fields_for_sysadmin(self):
        dataset_dict = _get_action('package_show')(_context('testsysadmin'), {'id': HIDDEN_FIELDS_DATASET})
        resource = dataset_dict['resources'][0]
        assert dataset_dict['maintainer_email'] == MAINTAINER_EMAIL
        assert resource['url'] == QUARANTINED_URL
        assert resource['sdd_report'] == SDD_REPORT
        assert resource['sensitive'] == SENSITIVE
        assert resource['qa_hapi_report'] == QA_HAPI_REPORT
        assert DATA_DICTIONARY_MARKER in json.dumps(resource['hdx_data_dictionary'])

    @pytest.mark.parametrize('user', [None, HIDDEN_FIELDS_PLAIN_USER, HIDDEN_FIELDS_MEMBER])
    def test_resource_search_returns_no_field_package_show_hides(self, user):
        result = _get_action('resource_search')(_context(user), dict(RESOURCE_SEARCH_BY_NAME))
        assert result['count'] >= 1
        result_json = json.dumps(result, default=str)
        for marker in HIDDEN_MARKERS:
            assert marker not in result_json

    @pytest.mark.parametrize('user', [None, HIDDEN_FIELDS_PLAIN_USER, HIDDEN_FIELDS_MEMBER])
    def test_resource_search_cannot_filter_on_url(self, user):
        with pytest.raises(tk.ValidationError):
            _get_action('resource_search')(_context(user), {'query': 'url:markerquarantinedfile'})

    def test_resource_search_keeps_hidden_fields_for_sysadmin(self):
        result = _get_action('resource_search')(_context('testsysadmin'), {'query': 'url:markerquarantinedfile'})
        resource = result['results'][0]
        assert resource['url'] == QUARANTINED_URL
        assert resource['sdd_report'] == SDD_REPORT
        assert resource['qa_hapi_report'] == QA_HAPI_REPORT

    def test_resource_search_keeps_quarantined_url_for_org_editor(self):
        result = _get_action('resource_search')(_context(HIDDEN_FIELDS_EDITOR), dict(RESOURCE_SEARCH_BY_NAME))
        assert result['results'][0]['url'] == QUARANTINED_URL

    def test_resource_search_works_over_get(self):
        res = self.app.get('/api/action/resource_search', params=dict(RESOURCE_SEARCH_BY_NAME))
        assert res.status_code == 200
        assert 'Resource with hidden fields' in res.body
        for marker in HIDDEN_MARKERS:
            assert marker not in res.body

    def test_package_search_plain_fields_and_collapse_work_for_anonymous(self):
        result = _get_action('package_search')(_context(), dict(SEARCH_BY_NAME, fl='id name title'))
        assert [d['name'] for d in result['results']] == [HIDDEN_FIELDS_DATASET]

        result = _get_action('package_search')(_context(), dict(SEARCH_COLLAPSED_BY_ORG))
        assert result['count'] == 1
        assert result['expanded']['hdx-test-org']['numFound'] >= 1

    @pytest.mark.parametrize('user', [None, HIDDEN_FIELDS_PLAIN_USER])
    @pytest.mark.parametrize('variant', sorted(ACTIVITY_VARIANTS))
    def test_activity_api_returns_no_field_package_show_hides(self, user, variant):
        result_json = json.dumps(_activity_call_or_none(user, variant), default=str)
        for marker in HIDDEN_MARKERS:
            assert marker not in result_json

    @pytest.mark.parametrize('variant', sorted(ACTIVITY_VARIANTS))
    def test_activity_api_returns_no_sdd_or_qa_field_to_org_editor(self, variant):
        result_json = json.dumps(_activity_call_or_none(HIDDEN_FIELDS_EDITOR, variant), default=str)
        for marker in SDD_QA_MARKERS:
            assert marker not in result_json

    def test_activity_snapshot_keeps_hidden_fields_for_sysadmin(self):
        activity_list = _get_action('package_activity_list')(_context('testsysadmin'), {'id': HIDDEN_FIELDS_DATASET})
        dataset_dict = activity_list[0]['data']['package']
        resource = dataset_dict['resources'][0]
        assert dataset_dict['maintainer_email'] == MAINTAINER_EMAIL
        assert resource['url'] == QUARANTINED_URL
        assert resource['sdd_report'] == SDD_REPORT
        assert resource['sensitive'] == SENSITIVE
        assert resource['qa_hapi_report'] == QA_HAPI_REPORT
        assert DATA_DICTIONARY_MARKER in json.dumps(resource['hdx_data_dictionary'])

    def test_activity_snapshot_keeps_url_and_maintainer_email_for_org_editor(self):
        activity_list = _get_action('package_activity_list')(_context(HIDDEN_FIELDS_EDITOR), {'id': HIDDEN_FIELDS_DATASET})
        dataset_dict = activity_list[0]['data']['package']
        assert dataset_dict['maintainer_email'] == MAINTAINER_EMAIL
        assert dataset_dict['resources'][0]['url'] == QUARANTINED_URL

        result = _get_action('activity_diff')(_context(HIDDEN_FIELDS_EDITOR), {
            'id': activity_list[0]['id'], 'object_type': 'package', 'diff_type': 'html'})
        assert result['activities'][1]['id'] == activity_list[0]['id']
        assert HIDDEN_FIELDS_DATASET in result['diff']
        assert 'markerquarantinedfile' in result['diff']

    def test_activity_list_keeps_public_fields_for_anonymous(self):
        activity_list = _get_action('package_activity_list')(_context(), {'id': HIDDEN_FIELDS_DATASET})
        dataset_dict = activity_list[0]['data']['package']
        assert dataset_dict['name'] == HIDDEN_FIELDS_DATASET
        assert dataset_dict['title'] == 'Dataset with hidden resource fields'
        assert dataset_dict['type'] == 'dataset'
        assert dataset_dict['resources'][0]['name'] == 'Resource with hidden fields'
        assert dataset_dict['resources'][0]['format'] == 'CSV'

    @pytest.mark.parametrize('user', [None, HIDDEN_FIELDS_PLAIN_USER])
    def test_package_show_edit_returns_no_sdd_field_to_non_editor(self, user):
        dataset_dict = _get_action('package_show_edit')(_context(user), {'id': HIDDEN_FIELDS_DATASET})
        result_json = json.dumps(dataset_dict, default=str)
        assert dataset_dict['resources'][0]['name'] == 'Resource with hidden fields'
        assert SDD_REPORT not in result_json
        assert SENSITIVE not in result_json

    def test_package_show_edit_keeps_sdd_fields_for_sysadmin(self):
        dataset_dict = _get_action('package_show_edit')(_context('testsysadmin'), {'id': HIDDEN_FIELDS_DATASET})
        resource = dataset_dict['resources'][0]
        assert resource['sdd_report'] == SDD_REPORT
        assert resource['sensitive'] == SENSITIVE

    def test_package_show_edit_keeps_upload_file_name_for_org_editor(self):
        dataset_id, _ = _create_dataset_with_sdd_fields('sdd-upload-name-dataset')
        _get_action('resource_create')(_context('testsysadmin'), {
            'package_id': dataset_id,
            'url': UPLOAD_FILE_NAME,
            'resource_type': 'file.upload',
            'url_type': 'upload',
            'format': 'CSV',
            'name': UPLOAD_FILE_NAME,
        })
        dataset_dict = _get_action('package_show_edit')(_context(HIDDEN_FIELDS_EDITOR), {'id': dataset_id})
        upload_urls = [r['url'] for r in dataset_dict['resources'] if r['name'] == UPLOAD_FILE_NAME]
        assert upload_urls == [UPLOAD_FILE_NAME]

    @pytest.mark.parametrize('variant', sorted(CONTRIBUTE_EDIT_VARIANTS))
    def test_contribute_edit_by_org_editor_keeps_stored_sdd_fields(self, variant):
        name = 'sdd-contribute-' + variant
        dataset_id, resource_id = _create_dataset_with_sdd_fields(name)
        _contribute_edit(self.app, HIDDEN_FIELDS_EDITOR, name, dataset_id, resource_id,
                         CONTRIBUTE_EDIT_VARIANTS[variant])
        dataset_dict = _stored_dataset(dataset_id)
        assert dataset_dict['notes'] == EDITED_NOTES
        assert dataset_dict['resources'][0]['sensitive'] == SENSITIVE
        assert dataset_dict['resources'][0]['sdd_report'] == SDD_REPORT

    def test_resource_edit_form_does_not_let_org_editor_change_sdd_fields(self):
        dataset_id, resource_id = _create_dataset_with_sdd_fields('sdd-resource-edit-dataset')
        self.app.post('/dataset/{}/resource/{}/edit'.format(dataset_id, resource_id), params={
            'save': '',
            'url': 'https://example.org/sdd-file.csv',
            'name': 'Resource with SDD fields',
            'format': 'CSV',
            'resource_type': 'api',
            'description': EDITED_DESCRIPTION,
            'sensitive': EDITED_SENSITIVE,
            'sdd_report': EDITED_SDD_REPORT,
        }, headers={'Authorization': _token(HIDDEN_FIELDS_EDITOR)}, follow_redirects=False)
        resource = _stored_dataset(dataset_id)['resources'][0]
        assert resource['description'] == EDITED_DESCRIPTION
        assert resource['sensitive'] == SENSITIVE
        assert resource['sdd_report'] == SDD_REPORT

    def test_contribute_edit_lets_sdd_manager_change_sdd_fields(self):
        name = 'sdd-contribute-manager-dataset'
        dataset_id, resource_id = _create_dataset_with_sdd_fields(name)
        _contribute_edit(self.app, HIDDEN_FIELDS_SDD_MANAGER, name, dataset_id, resource_id,
                         {'sensitive': EDITED_SENSITIVE, 'sdd_report': EDITED_SDD_REPORT})
        resource = _stored_dataset(dataset_id)['resources'][0]
        assert resource['sensitive'] == EDITED_SENSITIVE
        assert resource['sdd_report'] == EDITED_SDD_REPORT

    def test_resource_patch_by_org_editor_keeps_stored_sdd_fields(self):
        dataset_id, resource_id = _create_dataset_with_sdd_fields('sdd-resource-patch-dataset')
        _get_action('resource_patch')(_context(HIDDEN_FIELDS_EDITOR),
                                      {'id': resource_id, 'description': EDITED_DESCRIPTION})
        resource = _stored_dataset(dataset_id)['resources'][0]
        assert resource['description'] == EDITED_DESCRIPTION
        assert resource['sensitive'] == SENSITIVE
        assert resource['sdd_report'] == SDD_REPORT
