import pytest
import mock

from ckanext.hdx_theme.tests.hdx_test_with_inds_and_orgs import HDXWithIndsAndOrgsTest

MODULE = 'ckanext.hdx_theme.util.analytics_api'


@pytest.mark.ckan_config("hdx.analytics.track_api", "true")
@pytest.mark.ckan_config("hdx.analytics.track_api.exclude_browsers", "Chrome,Firefox,Safari,Edge,Internet Explorer,Opera,IE")
@pytest.mark.ckan_config("hdx.analytics.track_api.exclude_other", "A_Quick_Example,test,HDXINTERNAL")
class TestRobotApiCall(HDXWithIndsAndOrgsTest):

    DATASET_ID = 'test_dataset_1'

    @mock.patch(MODULE + '.SEND_API_CALLS_TO_MIXPANEL', True)
    @mock.patch(MODULE + '._send_to_queue')
    def test_event_not_sent_for_controller(self, mocked_send_to_q):

        res = self.app.get('/dataset/{}'.format(self.DATASET_ID))
        call_count = mocked_send_to_q.call_count
        assert call_count == 0

    @mock.patch(MODULE + '.SEND_API_CALLS_TO_MIXPANEL', True)
    @mock.patch(MODULE + '._send_to_queue')
    def test_event_sent_for_direct_api_call(self, mocked_send_to_q):
        res = self.app.get('/api/action/package_show?id={}'.format(self.DATASET_ID))
        call_count = mocked_send_to_q.call_count
        assert call_count == 1

    @mock.patch(MODULE + '.SEND_API_CALLS_TO_MIXPANEL', True)
    @mock.patch(MODULE + '._send_to_queue')
    def test_event_not_sent_for_excluded_browser(self, mocked_send_to_q):
        firefox_ua = 'Mozilla/5.0 (X11; Linux x86_64; rv:67.0) Gecko/20100101 Firefox/67.0'
        res = self.app.get('/api/action/package_show?id={}'.format(self.DATASET_ID),
                           headers={
                               'User-Agent': firefox_ua
                           })
        call_count = mocked_send_to_q.call_count
        assert call_count == 0

    @mock.patch(MODULE + '.SEND_API_CALLS_TO_MIXPANEL', False)
    @mock.patch(MODULE + '.log')
    @mock.patch(MODULE + '._send_to_queue')
    def test_event_logged_not_sent_when_sending_disabled(self, mocked_send_to_q, mocked_log):
        self.app.get('/api/action/package_show?id={}'.format(self.DATASET_ID),
                     headers={
                         'User-Agent': 'python-requests/2.31.0',
                         'X-Real-IP': '8.8.8.8',
                     })
        assert mocked_send_to_q.call_count == 0
        mocked_log.info.assert_called_once()

        args, kwargs = mocked_log.info.call_args
        assert args[0] == 'robot api call'
        fields = kwargs['extra']
        assert fields['analytics_event_name'] == 'robot api call'
        assert fields['analytics_action_name'] == 'package_show'
        assert fields['analytics_event_source'] == 'api'
        assert fields['analytics_user_agent'] == 'python-requests/2.31.0'
        assert fields['analytics_ip'] == '8.8.8.8'
        assert fields['analytics_distinct_id']
        assert 'analytics_browser' in fields
        assert 'analytics_current_url' in fields
        assert all(key.startswith('analytics_') for key in fields)
        assert not any(' ' in key or '$' in key or 'token' in key for key in fields)

    @mock.patch(MODULE + '.SEND_API_CALLS_TO_MIXPANEL', False)
    @mock.patch(MODULE + '.log')
    @mock.patch(MODULE + '._send_to_queue')
    def test_event_not_logged_for_excluded_browser(self, mocked_send_to_q, mocked_log):
        firefox_ua = 'Mozilla/5.0 (X11; Linux x86_64; rv:67.0) Gecko/20100101 Firefox/67.0'
        self.app.get('/api/action/package_show?id={}'.format(self.DATASET_ID),
                     headers={
                         'User-Agent': firefox_ua
                     })
        assert mocked_send_to_q.call_count == 0
        assert mocked_log.info.call_count == 0
