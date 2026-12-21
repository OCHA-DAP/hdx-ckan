from typing import Dict

import mock
import pytest
from mock.mock import MagicMock

import ckan.plugins.toolkit as tk
import ckan.model as model
import ckan.tests.factories as factories

import ckanext.hdx_users.helpers.tokens as tokens
import ckanext.hdx_users.model as umodel

from ckan.tests.helpers import CKANTestApp
from ckanext.hdx_theme.tests.hdx_test_util import get_csrf_form_field
from ckanext.hdx_users.helpers.reset_password import make_key

from ckanext.hdx_users.tests.test_onboarding_v2.helper import (
    _apply_for_user_account,
    _validate_account,
    _attempt_login,
    USERNAME,
    PASSWORD,
    FULLNAME
)

_get_action = tk.get_action
h = tk.h

GUEST_EMAIL = 'guest@test.ttt'
NEW_USER_EMAIL = 'new_user@test.ttt'
CHANGED_EMAIL = 'changed@test.ttt'


@pytest.fixture(autouse=True)
def close_db_session():
    yield
    model.Session.remove()



@pytest.mark.usefixtures('hdx_clean_db', 'clean_index', 'with_request_context')
@mock.patch('ckanext.hdx_users.helpers.tokens.send_validation_email')
def test_validation_token(mock_send_validation_email: MagicMock, app: CKANTestApp):
    user_detail_result = _apply_for_user_account(app)
    assert user_detail_result.status_code == 200
    assert mock_send_validation_email.call_count == 1

    token = mock_send_validation_email.call_args[0][1]['token']

    user_dict_before_validation = _get_action('user_show')({}, {'id': 'test_user'})
    token_dict_before_validation = tokens.token_show({'ignore_auth': True}, user_dict_before_validation)
    assert user_dict_before_validation['state'] == 'pending'
    assert token_dict_before_validation['valid'] == False

    first_char = 'b' if token[0] == 'a' else 'a'
    fake_token1 = first_char + token[1:]
    fake_token1_response = _validate_account(app, fake_token1)
    assert fake_token1_response.status_code == 404, 'Cannot validate account with wrong token'

    empty_user_agent_response = \
        app.get(h.url_for('hdx_user_onboarding.validate_account', token=token), headers={'User-Agent': ' '})
    assert empty_user_agent_response.status_code == 404, 'Cannot validate account from request with empty user agent'

    head_response = app.test_client().head(
        h.url_for('hdx_user_onboarding.validate_account', token=token), headers={'User-Agent': 'onboarding-test-UA'}
    )
    assert head_response.status_code == 404, 'Cannot validate account via HEAD request'

    account_validation_response = _validate_account(app, token)
    assert account_validation_response.status_code == 200
    assert 'your HDX account has been created' in account_validation_response.body
    user_dict_after_validation = _get_action('user_show')({}, {'id': 'test_user'})
    token_dict_after_validation = tokens.token_show({'ignore_auth': True}, user_dict_after_validation)
    assert user_dict_after_validation['state'] == 'active'
    assert token_dict_after_validation['valid'] == True

    account_revalidation_response = _validate_account(app, token)
    assert 'Your account has been already validated' in account_revalidation_response.body

    url = h.url_for('hdx_user_onboarding.verify_email', user_id=user_dict_after_validation.get('id'))
    result = app.get(url)
    expected_url = '/signup/validated-account/{0}'.format(user_dict_after_validation.get('id'))
    assert result.status_code == 200
    assert expected_url in result.request.url, 'User should be redirected to the validated account page when ' \
                                               'accessing the email verification page after successfully validating ' \
                                               'the account'
    assert 'Your account has been already validated' in result.body


@pytest.mark.usefixtures('hdx_clean_db', 'clean_index', 'with_request_context')
@mock.patch('ckanext.hdx_users.helpers.tokens.send_validation_email')
def test_validation_token_expiration(mock_send_validation_email: MagicMock, app: CKANTestApp):
    user_detail_result = _apply_for_user_account(app)
    assert user_detail_result.status_code == 200

    initial_token = mock_send_validation_email.call_args[0][1]['token']
    token_obj = umodel.ValidationToken.get_by_token(initial_token)
    user_id = token_obj.user_id

    expired_token = make_key(-5) # create a key that expired already 5 mins ago
    token_obj.token = expired_token
    model.Session.commit()

    expired_token_response = _validate_account(app, expired_token)
    assert expired_token_response.status_code == 404

    initial_token_response = _validate_account(app, initial_token)
    assert initial_token_response.status_code == 404

    token_obj = umodel.ValidationToken.get(user_id=user_id)
    token_obj.token = initial_token
    model.Session.commit()

    expired_token_response = _validate_account(app, expired_token)
    assert expired_token_response.status_code == 404

    initial_token_response = _validate_account(app, initial_token)
    assert initial_token_response.status_code == 200


@pytest.mark.usefixtures('hdx_clean_db', 'clean_index', 'with_request_context')
@mock.patch('ckanext.hdx_users.views.onboarding.send_username_confirmation_email')
def test_validation_without_mailchimp_optin_extra(mock_send_username_confirmation_email: MagicMock,
                                                   app: CKANTestApp):
    user_dict = factories.User(name='no_optin_user', email='no_optin_user@test.ttt')
    token = _get_action('token_create')({'model': model, 'session': model.Session, 'ignore_auth': True},
                                        user_dict)['token']

    account_validation_response = _validate_account(app, token)
    assert account_validation_response.status_code == 200
    assert 'your HDX account has been created' in account_validation_response.body
    assert _get_action('user_show')({}, {'id': user_dict['id']})['state'] == 'active'




@pytest.mark.usefixtures('hdx_clean_db', 'clean_index', 'with_request_context')
@pytest.mark.ckan_config('ckanext.security.brute_force_key', 'user_name')
@mock.patch('ckanext.security.authenticator.LoginThrottle')
@mock.patch('ckanext.hdx_users.views.onboarding.send_username_confirmation_email')
@mock.patch('ckanext.hdx_users.helpers.tokens.send_validation_email')
def test_user_login(mock_send_validation_email: MagicMock, mock_send_username_confirmation_email: MagicMock,
                    MockLoginThrottle: MagicMock, app: CKANTestApp):
    '''
    Some unusual config changes and mocks are used here to go around the brute force protection logic from
    ckanext.security:
    -  The simulated test HTTP requests don't have an IP address, so we tell the security plugin to use the
       username instead for counting failed login attempts (hence the `ckanext.security.brute_force_key` config change)
    -  We don't have redis when running the tests. So the security plugin cannot store the information about how many
       failed login attempts there are per username. That's why we mock the
       `ckanext.security.authenticator.LoginThrottle` class and it's `is_locked` method.
    '''
    MockLoginThrottle.return_value.is_locked.return_value = False
    user_detail_result = _apply_for_user_account(app)
    assert mock_send_username_confirmation_email.call_count == 0

    login_response_before_validation = _attempt_login(app)
    assert 'Login failed' in login_response_before_validation

    token = mock_send_validation_email.call_args[0][1]['token']
    _validate_account(app, token)
    assert mock_send_username_confirmation_email.call_count == 1
    _get_action('user_show')({}, {'id': USERNAME})

    login_response_after_validation = _attempt_login(app)
    assert FULLNAME in login_response_after_validation


def _create_shadow_account(email: str) -> Dict:
    context = {'model': model, 'session': model.Session, 'ignore_auth': True}
    return _get_action('hdx_shadow_user_create')(context, {'email': email})


def _post_in_session(client, url: str, data: Dict):
    post_data = dict(data)
    post_data.update(get_csrf_form_field(client))
    return client.post(url, data=post_data)


def _sign_up_in_session(client, email: str, additional_params: Dict = None):
    post_dict = {
        'fullname': FULLNAME,
        'email': email,
        'email2': email,
        'name': USERNAME,
        'password1': PASSWORD,
        'password2': PASSWORD,
        'user_info_accept_terms': '',
    }
    post_dict.update(additional_params or {})
    return _post_in_session(client, h.url_for('hdx_user_onboarding.user-info'), post_dict)


def _change_email_in_session(client, email: str):
    return _post_in_session(client, h.url_for('hdx_user_onboarding.change_email'), {'email': email, 'email2': email})


def _validation_email_recipients(mock_send_validation_email: MagicMock) -> list:
    return [call[0][0]['email'] for call in mock_send_validation_email.call_args_list]


@pytest.mark.usefixtures('hdx_clean_db', 'clean_index', 'with_request_context')
@pytest.mark.parametrize('scenario', ['shadow-claim', 'shadow-claim-with-state', 'pending-set-to-shadow'])
@mock.patch('ckanext.hdx_users.helpers.tokens.send_validation_email')
def test_shadow_account_email_cannot_change_during_signup(mock_send_validation_email: MagicMock, scenario: str,
                                                          app: CKANTestApp):
    client = app.test_client()
    if scenario == 'pending-set-to-shadow':
        _sign_up_in_session(client, GUEST_EMAIL)
        user_obj = model.User.by_name(USERNAME)
        user_obj.state = 'shadow'
        model.Session.commit()
        shadow_user_id = user_obj.id
    else:
        shadow_user = _create_shadow_account(GUEST_EMAIL)
        assert shadow_user['action_performed'] == 'created-shadow-account'
        shadow_user_id = shadow_user['id']
        additional_params = {'state': 'pending'} if scenario == 'shadow-claim-with-state' else None
        _sign_up_in_session(client, GUEST_EMAIL, additional_params)

    _change_email_in_session(client, CHANGED_EMAIL)

    user_dict = _get_action('user_show')({'keep_email': True}, {'id': shadow_user_id})
    assert user_dict['email'] == GUEST_EMAIL
    assert CHANGED_EMAIL not in _validation_email_recipients(mock_send_validation_email)


@pytest.mark.usefixtures('hdx_clean_db', 'clean_index', 'with_request_context')
@pytest.mark.ckan_config('ckanext.security.brute_force_key', 'user_name')
@mock.patch('ckanext.security.authenticator.LoginThrottle')
@mock.patch('ckanext.hdx_users.views.onboarding.send_username_confirmation_email')
@mock.patch('ckanext.hdx_users.helpers.tokens.send_validation_email')
def test_shadow_account_owner_can_claim_it(mock_send_validation_email: MagicMock,
                                           mock_send_username_confirmation_email: MagicMock,
                                           MockLoginThrottle: MagicMock, app: CKANTestApp):
    MockLoginThrottle.return_value.is_locked.return_value = False
    shadow_user = _create_shadow_account(GUEST_EMAIL)

    user_detail_result = _apply_for_user_account(app, {'email': GUEST_EMAIL, 'email2': GUEST_EMAIL})
    assert user_detail_result.status_code == 200
    assert _validation_email_recipients(mock_send_validation_email) == [GUEST_EMAIL]

    token = mock_send_validation_email.call_args[0][1]['token']
    account_validation_response = _validate_account(app, token)
    assert account_validation_response.status_code == 200

    user_dict = _get_action('user_show')({'keep_email': True}, {'id': shadow_user['id']})
    assert user_dict['name'] == USERNAME
    assert user_dict['email'] == GUEST_EMAIL
    assert user_dict['state'] == 'active'

    login_response = _attempt_login(app)
    assert FULLNAME in login_response


@pytest.mark.usefixtures('hdx_clean_db', 'clean_index', 'with_request_context')
@mock.patch('ckanext.hdx_users.helpers.tokens.send_validation_email')
def test_new_signup_can_change_email_in_same_session(mock_send_validation_email: MagicMock, app: CKANTestApp):
    client = app.test_client()
    _sign_up_in_session(client, NEW_USER_EMAIL)
    _change_email_in_session(client, CHANGED_EMAIL)

    user_dict = _get_action('user_show')({'keep_email': True}, {'id': USERNAME})
    assert user_dict['email'] == CHANGED_EMAIL
    assert user_dict['state'] == 'pending'
    assert _validation_email_recipients(mock_send_validation_email) == [NEW_USER_EMAIL, CHANGED_EMAIL]


