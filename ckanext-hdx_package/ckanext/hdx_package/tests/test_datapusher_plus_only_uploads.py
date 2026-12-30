"""
Tests that DataPusher+ only downloads the files uploaded to HDX.
The address of a link is chosen by the editor, so it could point to a service inside the network.
"""

import hashlib
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Callable, Dict, List, Optional, cast
from unittest import mock

import pytest

import ckan.model as model
import ckan.plugins.toolkit as tk
from ckan.types import Context

from ckanext.hdx_theme.tests.conftest import SYSADMIN_USER

_get_action = tk.get_action

CONTENT = b'name,value\nfirst,1\n'
PLUS = 'ckanext.datapusher_plus.'


class LocalServer:
    """ Answers any GET with the content or, if it's set, with a redirect. Keeps the paths that were requested. """

    def __init__(self):
        self.paths: List[str] = []
        self.redirect_to: Optional[str] = None
        self.before_answer: Callable[[], None] = lambda: None
        local_server = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                local_server.paths.append(self.path)
                local_server.before_answer()
                self.send_response(302 if local_server.redirect_to else 200)
                if local_server.redirect_to:
                    self.send_header('Location', local_server.redirect_to)
                self.send_header('Content-Length', '0' if local_server.redirect_to else str(len(CONTENT)))
                self.end_headers()
                if not local_server.redirect_to:
                    self.wfile.write(CONTENT)

            def log_message(self, *args):
                pass

        self._server = HTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self._server.server_port}'
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def close(self):
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture()
def hdx_server():
    server = LocalServer()
    yield server
    server.close()


@pytest.fixture()
def other_server():
    """ The file storage or an internal service, depending on the test """
    server = LocalServer()
    yield server
    server.close()


@pytest.fixture()
def run_job(monkeypatch, tmp_path, hdx_server: LocalServer) -> Callable[[str], Optional[str]]:
    """
    Runs the job and returns its error, if any.
    The job stops after the download, because the file has the hash of the resource.
    """
    import ckanext.datapusher_plus.jobs as jobs

    qsv = tmp_path / 'qsv'
    qsv.write_text('#!/bin/sh\necho "qsvdp 1.0.0-test"\n')
    qsv.chmod(0o755)
    for key, value in {'qsv_bin': str(qsv), 'file_bin': str(qsv), 'preview_rows': 0, 'download_timeout': 10,
                       'max_content_length': 1000000, 'chunk_size': 1024}.items():
        monkeypatch.setitem(tk.config, PLUS + key, value)
    monkeypatch.setattr(jobs.dph, 'add_pending_job', lambda *args, **kwargs: None)
    monkeypatch.setattr(jobs.utils, 'StoringHandler', lambda *args: logging.NullHandler())
    monkeypatch.setattr(jobs.utils, 'get_dp_plus_user_apitoken', lambda: 'test-token')

    def _run(resource_id: str) -> Optional[str]:
        job_input = {'metadata': {'resource_id': resource_id, 'ckan_url': hdx_server.url}}
        try:
            jobs.push_to_datastore(job_input, 'test-task')
        except jobs.utils.JobError as e:
            return str(e)
        return None

    return _run


def _change_resource(resource_id: str, **fields):
    context = cast(Context, {'model': model, 'session': model.Session, 'user': SYSADMIN_USER, 'ignore_auth': True})
    _get_action('resource_patch')(context, {'id': resource_id, **fields})


def _make_link(resource_id: str, url: str):
    _change_resource(resource_id, url=url, url_type='api', resource_type='api')


def _make_upload(resource_id: str):
    _change_resource(resource_id, url='hdx_test.csv', url_type='upload', resource_type='file.upload')


@pytest.fixture()
def resource_id(dataset_with_uploaded_resource: Dict) -> str:
    resource_id = dataset_with_uploaded_resource['resources'][0]['id']
    _change_resource(resource_id, hash=hashlib.md5(CONTENT).hexdigest())
    return resource_id


@pytest.mark.usefixtures('keep_db_tables_on_clean', 'hdx_clean_db', 'clean_index', 'with_request_context')
class TestOnlyUploadsAreDownloaded:

    def test_link_is_not_downloaded(self, run_job: Callable, resource_id: str, other_server: LocalServer):
        _make_link(resource_id, other_server.url + '/internal.csv')

        error = run_job(resource_id)

        assert other_server.paths == []
        assert 'Only uploaded files' in error

    @pytest.mark.parametrize('is_upload_again', [True, False])
    def test_upload_changed_to_a_link_during_the_request(self, app, run_job: Callable, resource_id: str,
                                                         hdx_server: LocalServer, other_server: LocalServer,
                                                         is_upload_again: bool):
        """ HDX's download page redirects to the link when the resource isn't an upload anymore """
        def change_resource():
            with app.flask_app.test_request_context():
                _make_link(resource_id, other_server.url + '/internal.csv')
                if is_upload_again:
                    _make_upload(resource_id)
                model.Session.remove()

        hdx_server.before_answer = change_resource
        hdx_server.redirect_to = other_server.url + '/internal.csv'

        error = run_job(resource_id)

        assert other_server.paths == []
        assert len(hdx_server.paths) == 1
        assert 'changed during the download' in error

    def test_upload_is_downloaded(self, run_job: Callable, resource_id: str, hdx_server: LocalServer):
        assert run_job(resource_id) is None
        assert len(hdx_server.paths) == 1
        assert hdx_server.paths[0].endswith(f'/resource/{resource_id}/download/hdx_test.csv')

    def test_upload_is_downloaded_from_the_file_storage(self, run_job: Callable, resource_id: str,
                                                        hdx_server: LocalServer, other_server: LocalServer):
        hdx_server.redirect_to = other_server.url + '/bucket/hdx_test.csv?signature=test'

        assert run_job(resource_id) is None
        assert other_server.paths == ['/bucket/hdx_test.csv?signature=test']


class TestAutomaticSubmit:

    @pytest.mark.parametrize('url_type, is_submitted', [('upload', True), ('api', False), (None, False)])
    def test_only_uploads_are_submitted(self, url_type: Optional[str], is_submitted: bool):
        from ckanext.datapusher_plus.plugin import DatapusherPlusPlugin

        submit = mock.Mock()
        actions = {
            'hdx_is_package_allowed_for_datastore': lambda context, data_dict: True,
            'task_status_show': mock.Mock(side_effect=tk.ObjectNotFound),
            'datapusher_submit': submit,
        }
        resource = {'id': 'test-resource', 'package_id': 'test-package', 'format': 'CSV', 'url_type': url_type}

        with mock.patch('ckanext.datapusher_plus.plugin.tk.get_action', side_effect=actions.get):
            DatapusherPlusPlugin._submit_to_datapusher(mock.Mock(), resource)

        assert submit.called is is_submitted
