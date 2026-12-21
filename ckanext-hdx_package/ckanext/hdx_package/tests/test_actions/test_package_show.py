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

log = logging.getLogger(__name__)


_get_action = tk.get_action

HIDDEN_FIELDS_DATASET = 'dataset_with_hidden_resource_fields'
HIDDEN_FIELDS_EDITOR = 'hidden_fields_editor'
HIDDEN_FIELDS_PLAIN_USER = 'hidden_fields_plain_user'
QUARANTINED_URL = 'https://quarantine.example.org/markerquarantinedfile.csv'
MAINTAINER_EMAIL = 'markermaintainer@maintainer.example.org'
SDD_REPORT = 'markersddreport'
SENSITIVE = 'sensitive-pd-and-non-pd'
QA_HAPI_REPORT = 'markerqahapireport'
DATA_DICTIONARY_MARKER = 'markerdatadictionary'
HIDDEN_MARKERS = ['markerquarantinedfile', 'markermaintainer', SDD_REPORT, SENSITIVE, QA_HAPI_REPORT,
                  DATA_DICTIONARY_MARKER]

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
}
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

        dataset_dict = _get_action('package_create')(_context('testsysadmin'), {
            'package_creator': 'test function',
            'private': False,
            'dataset_date': '[1960-01-01 TO 2012-12-31]',
            'caveats': 'These are the caveats',
            'license_other': 'TEST OTHER LICENSE',
            'methodology': 'This is a test methodology',
            'dataset_source': 'World Bank',
            'license_id': 'hdx-other',
            'name': HIDDEN_FIELDS_DATASET,
            'notes': 'This is a dataset with hidden resource fields',
            'title': 'Dataset with hidden resource fields',
            'groups': [{'name': 'roger'}],
            'owner_org': 'hdx-test-org',
            'resources': [{
                'url': QUARANTINED_URL,
                'resource_type': 'api',
                'format': 'CSV',
                'name': 'Resource with hidden fields',
            }],
        })
        resource_id = dataset_dict['resources'][0]['id']

        _get_action('resource_patch')(_context('testsysadmin'), {
            'id': resource_id,
            'sdd_report': SDD_REPORT,
            'sensitive': SENSITIVE,
            'qa_hapi_report': QA_HAPI_REPORT,
            'hdx_data_dictionary': json.dumps([
                {'field': 'col', 'label': 'Column', 'description': DATA_DICTIONARY_MARKER},
            ]),
        })
        _get_action('hdx_qa_resource_patch')(_context('testsysadmin'), {'id': resource_id, 'in_quarantine': True})
        _get_action('package_patch')(_context('testsysadmin'),
                                     {'id': dataset_dict['id'], 'maintainer_email': MAINTAINER_EMAIL})
        cls.app.post('/api/action/package_patch', json={'id': dataset_dict['id'], 'maintainer_email': MAINTAINER_EMAIL},
                     headers={'Authorization': cls.testsysadmin_token})
        search.rebuild(package_id=dataset_dict['id'])
        _get_action('follow_dataset')(_context(HIDDEN_FIELDS_PLAIN_USER), {'id': dataset_dict['id']})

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

    @pytest.mark.parametrize('user', [None, HIDDEN_FIELDS_PLAIN_USER])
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
