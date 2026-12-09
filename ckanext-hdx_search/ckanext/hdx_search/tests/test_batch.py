import pytest
import logging as logging
import six

import ckan.model as model
import ckan.plugins.toolkit as tk
import ckan.tests.factories as factories
import ckanext.hdx_theme.helpers.helpers as h
import ckanext.hdx_theme.tests.hdx_test_with_inds_and_orgs as hdx_test_with_inds_and_orgs

log = logging.getLogger(__name__)
get_action = tk.get_action

# @pytest.mark.skipif(six.PY3, reason=u"The hdx_org_group plugin is not available on PY3 yet")
class TestBatchResults(hdx_test_with_inds_and_orgs.HDXWithIndsAndOrgsTest):

    def test_results_are_batched(self):
        context = {
            'model': model,
            'session': model.Session,
            'user': 'testsysadmin'
        }
        data_dict1 = {
            'id': 'test_dataset_1',
            'batch': 'TEST_BATCH_ID'
        }
        data_dict2 = {
            'id': 'test_indicator_1',
            'batch': 'TEST_BATCH_ID'
        }
        self._get_action('package_patch')(context, data_dict1)
        self._get_action('package_patch')(context, data_dict2)

        url = h.url_for('hdx_dataset.search')
        result = self.app.get(url)
        assert 'Show 2 other recently updated datasets from' in result.body

        token = factories.APIToken(user='testsysadmin', expires_in=2, unit=60 * 60)['token']
        for sysadmin_url in (url, url + '?ext_private_datasets=0'):
            result = self.app.get(sysadmin_url, headers={'Authorization': token})
            assert 'Show 2 other recently updated datasets from' in result.body

        url_mobile = h.url_for('hdx_light_search.search')

        # we need a test client that doesn't redirect automatically, since /m/ pages now
        # always permanently redirect to their desktop equivalent
        test_client = self.get_backwards_compatible_test_client()
        result_mobile = test_client.get(url_mobile)
        assert result_mobile.status_code == 301, '/m/ pages should always permanently redirect to the desktop page'

        # headers = {
        #     'User-Agent': 'Mozilla/5.0 (Linux; Android 8.0.0; Pixel 2 XL Build/OPD1.170816.004) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/67.0.3396.87 Mobile Safari/537.36'
        # }
        # result_mobile = test_client.get(url_mobile, headers=headers)
        # assert 'Show 2 other recently updated datasets from' in result_mobile.body
