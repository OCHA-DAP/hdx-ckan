import mock
import pytest

import ckanext.hdx_theme.util.jql as jql

FULL_CONFIG = {
    'ckan.site_id': 'default',
    'ckan.site_url': 'https://data.humdata.org',
    jql.CONFIG_KEY_PROJECT_ID: '1234567',
    jql.CONFIG_KEY_SA_USERNAME: 'sa-username',
    jql.CONFIG_KEY_SA_SECRET: 'sa-secret',
}

REQUIRED_KEYS = [jql.CONFIG_KEY_PROJECT_ID, jql.CONFIG_KEY_SA_USERNAME, jql.CONFIG_KEY_SA_SECRET]


def _config_without(*keys):
    return {k: v for k, v in FULL_CONFIG.items() if k not in keys}


class TestValidateMixpanelJqlConfig(object):

    def test_all_keys_set(self):
        jql.validate_mixpanel_jql_config(FULL_CONFIG)

    @pytest.mark.parametrize('missing_key', REQUIRED_KEYS)
    def test_missing_key_raises(self, missing_key):
        with pytest.raises(RuntimeError) as exc_info:
            jql.validate_mixpanel_jql_config(_config_without(missing_key))
        message = str(exc_info.value)
        assert missing_key in message
        for value in ('1234567', 'sa-username', 'sa-secret'):
            assert value not in message

    @pytest.mark.parametrize('missing_key', REQUIRED_KEYS)
    def test_empty_value_raises(self, missing_key):
        app_config = dict(FULL_CONFIG)
        app_config[missing_key] = ''
        with pytest.raises(RuntimeError):
            jql.validate_mixpanel_jql_config(app_config)

    def test_local_instance_is_exempt(self):
        app_config = _config_without(*REQUIRED_KEYS)
        app_config['ckan.site_url'] = 'http://data.humdata.local'
        jql.validate_mixpanel_jql_config(app_config)

    def test_local_suffix_must_be_the_host_end(self):
        app_config = _config_without(*REQUIRED_KEYS)
        app_config['ckan.site_url'] = 'https://data.local.humdata.org'
        with pytest.raises(RuntimeError):
            jql.validate_mixpanel_jql_config(app_config)

    def test_test_site_is_exempt(self):
        app_config = _config_without(*REQUIRED_KEYS)
        app_config['ckan.site_id'] = jql.TEST_SITE_ID
        jql.validate_mixpanel_jql_config(app_config)


class TestJqlRequest(object):

    @mock.patch.object(jql, 'CONFIG_SA_SECRET', 'sa-secret')
    @mock.patch.object(jql, 'CONFIG_SA_USERNAME', 'sa-username')
    @mock.patch.object(jql, 'CONFIG_PROJECT_ID', '1234567')
    @mock.patch.object(jql, 'config', {'ckan.site_id': 'default'})
    @mock.patch('ckanext.hdx_theme.util.jql.requests.post')
    def test_request_uses_query_api_with_project_id(self, mocked_post):
        mocked_post.return_value.json.return_value = [{'dataset_id': 'abc', 'value': 3}]

        result = jql.JqlQueryExecutor('some JQL script').run_query(jql.MappingResultTransformer('dataset_id'))

        assert result == {'abc': 3}
        mocked_post.assert_called_once_with(
            'https://mixpanel.com/api/query/jql',
            params={'project_id': '1234567'},
            data={'script': 'some JQL script'},
            auth=('sa-username', 'sa-secret'),
        )
