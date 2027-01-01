import contextlib
import io
import json
import os
from pathlib import Path
import threading
import tempfile
import unittest
from unittest.mock import patch
import urllib.request
import urllib.error
import server

class WaveTests(unittest.TestCase):
    def setUp(self):
        server.CACHE.clear()
        server.AI_PROBE.update(attempt=0.0, value=None)
        with server.LOCK:
            server.SUMMARY.clear()
            server.SUMMARY.update(status='idle', text='', error='')

    def test_null_winner_never_inferred_from_pool(self):
        row = {'artist1': {'name': 'A', 'poolSol': 100}, 'artist2': {'name': 'B', 'poolSol': 1},
               'winnerSide': None, 'winnerDecided': True, 'type': 'quick'}
        result = server.battle(row)
        self.assertEqual(result['result'], 'No winner recorded')
        self.assertEqual(result['label'], 'Songs')
        row['winnerSide'] = 'artist2'
        self.assertEqual(server.battle(row)['result'], 'Winner: B')
        self.assertEqual(server.battle(row, True)['label'], 'Event')

    def test_cache_retains_data_and_marks_failure_stale(self):
        with patch.object(server, 'fetch', return_value={'usd': 1}) as fetch:
            first = server.cached('example')
            server.cached('example')
            self.assertEqual(fetch.call_count, 1)
        server.CACHE['example']['attempt'] -= 100
        with patch.object(server, 'fetch', side_effect=TimeoutError('offline')) as fetch:
            failed = server.cached('example')
            server.cached('example')
            self.assertEqual(fetch.call_count, 1)
        self.assertTrue(failed['stale'])
        self.assertEqual(failed['error'], 'Upstream timed out')
        self.assertEqual(failed['data'], first['data'])
        self.assertEqual(failed['fetchedAt'], first['fetchedAt'])

    def test_upstream_errors_are_classified(self):
        cases = (
            (TimeoutError(), 'Upstream timed out'),
            (urllib.error.URLError(TimeoutError()), 'Upstream timed out'),
            (urllib.error.URLError('Connection refused'), 'Upstream unreachable'),
            (urllib.error.HTTPError('https://example', 429, 'Too Many', {}, None),
             'Upstream rate-limited (HTTP 429)'),
            (urllib.error.HTTPError('https://example', 503, 'Unavailable', {}, None),
             'Upstream server error (HTTP 503)'),
            (urllib.error.HTTPError('https://example', 404, 'Missing', {}, None),
             'Upstream rejected request (HTTP 404)'),
            (json.JSONDecodeError('Expecting value', '', 0), 'Upstream returned invalid JSON'),
            (ValueError('Response too large'), 'Response too large'),
        )
        for exc, message in cases:
            self.assertEqual(server.upstream_error(exc), message)

    def test_cache_retries_sooner_after_failure(self):
        with patch.object(server, 'fetch', side_effect=TimeoutError('offline')) as fetch:
            empty = server.cached('cold', ttl=60, failure_ttl=15)
            self.assertTrue(empty['stale'])
            self.assertEqual(empty['data'], {})
            self.assertEqual(empty['error'], 'Upstream timed out')
            server.cached('cold', ttl=60, failure_ttl=15)
            self.assertEqual(fetch.call_count, 1)
            server.CACHE['cold']['attempt'] -= 16
            server.cached('cold', ttl=60, failure_ttl=15)
            self.assertEqual(fetch.call_count, 2)
        with patch.object(server, 'fetch', return_value={'ok': True}) as fetch:
            server.CACHE['cold']['attempt'] -= 16
            recovered = server.cached('cold', ttl=60, failure_ttl=15)
            self.assertFalse(recovered['stale'])
            self.assertEqual(recovered['error'], '')
            self.assertEqual(fetch.call_count, 1)
            # Successful hit still holds for the full success TTL.
            server.CACHE['cold']['attempt'] -= 16
            server.cached('cold', ttl=60, failure_ttl=15)
            self.assertEqual(fetch.call_count, 1)

    def test_search_and_prices_preserve_stale_envelope(self):
        coin = {'id': 'bitcoin', 'name': 'Bitcoin', 'symbol': 'btc', 'market_cap_rank': 1}
        with patch.object(server, 'fetch', return_value={'coins': [coin]}):
            first = server.search('bitcoin')
        self.assertFalse(first['stale'])
        self.assertEqual(first['coins'][0]['id'], 'bitcoin')
        key = next(iter(server.CACHE))
        server.CACHE[key]['attempt'] -= 400
        with patch.object(server, 'fetch', side_effect=urllib.error.URLError('offline')):
            stale = server.search('bitcoin')
        self.assertTrue(stale['stale'])
        self.assertEqual(stale['error'], 'Upstream unreachable')
        self.assertEqual(stale['coins'][0]['id'], 'bitcoin')
        self.assertEqual(stale['fetchedAt'], first['fetchedAt'])
        with patch.object(server, 'fetch', side_effect=urllib.error.HTTPError(
                'https://example', 429, 'Too Many', {}, None)):
            prices = server.prices('solana,ethereum')
        self.assertTrue(prices['stale'])
        self.assertEqual(prices['error'], 'Upstream rate-limited (HTTP 429)')
        self.assertEqual(prices['data'], {})

    def test_wave_surfaces_classified_upstream_errors(self):
        def fake(url, ttl=60, failure_ttl=15):
            return {'data': {}, 'fetchedAt': None, 'stale': True, 'error': 'Upstream unreachable'}
        with patch.object(server, 'cached', side_effect=fake):
            payload = server.wave()
        self.assertTrue(payload['stale'])
        self.assertEqual(payload['battles'], [])
        self.assertEqual(payload['errors']['feed'], 'Upstream unreachable')

    def test_summary_failure_releases_lock(self):
        server.SUMMARY_LOCK.acquire()
        with patch.object(server, 'wave', return_value={'battles': []}):
            server.summary_worker()
        self.assertEqual(server.SUMMARY['status'], 'error')
        self.assertFalse(server.SUMMARY_LOCK.locked())

    def test_cli_configuration(self):
        args = server.parse_args(['--port', '9123', '--handle', '@Artist', '--model', 'custom'])
        self.assertEqual((args.port, args.handle, args.model), (9123, 'Artist', 'custom'))
        self.assertEqual(server.parse_args([]).handle, '')
        for argv in (['--port', '0'], ['--handle', 'bad handle'], ['--model', '']):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                server.parse_args(argv)

    def test_diagnostics_do_not_contact_network(self):
        with patch.object(server, 'fetch', side_effect=AssertionError('network')), \
             patch.object(server, 'ThreadingHTTPServer', side_effect=AssertionError('socket')), \
             patch.object(server, 'local_recap', side_effect=AssertionError('AI')), \
             patch.object(server, 'PORT', server.PORT), patch.object(server, 'HANDLE', ''), \
             patch.object(server, 'MODEL', server.MODEL), tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('index.html', 'app.js', 'style.css'):
                (root / name).write_text('asset')
            output = io.StringIO()
            with patch.object(server, 'WEB_ROOT', root), contextlib.redirect_stdout(output):
                self.assertEqual(server.main(['--check']), 0)
            self.assertEqual(json.loads(output.getvalue())['network'], 'not contacted')

    def test_health_identifies_wavedesk_without_probing_ollama(self):
        payload = server.health_payload(8992)
        self.assertTrue(payload['ok'])
        self.assertEqual(payload['app'], 'WaveDesk')
        self.assertEqual(payload['port'], 8992)
        self.assertEqual(payload['localAI']['status'], 'unchecked')
        self.assertIn('not probed', payload['localAI']['detail'].lower())
        server.AI_PROBE['value'] = {'status': 'ready', 'model': 'x', 'detail': 'ok', 'checkedAt': 'now'}
        self.assertEqual(server.health_payload(1)['localAI']['status'], 'ready')

    def test_probe_running_desk_detects_live_wavedesk(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            found = server.probe_running_desk(httpd.server_port)
            self.assertTrue(found['running'])
            self.assertEqual(found['health']['app'], 'WaveDesk')
            self.assertEqual(found['health']['port'], httpd.server_port)
            self.assertIn('already serving', found['detail'])
            missing = server.probe_running_desk(httpd.server_port + 277)
            self.assertFalse(missing['running'])
            self.assertIsNone(missing['health'])
            self.assertIn('No WaveDesk response', missing['detail'])
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join()

    def test_probe_running_desk_rejects_foreign_http(self):
        class Foreign(server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = b'{"ok": true, "app": "other"}'
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                pass

        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), Foreign)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            result = server.probe_running_desk(httpd.server_port)
            self.assertFalse(result['running'])
            self.assertEqual(result['health']['app'], 'other')
            self.assertIn('not WaveDesk', result['detail'])
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join()

    def test_probe_running_desk_ignores_http_proxy(self):
        class Proxy(server.BaseHTTPRequestHandler):
            hits = 0

            def do_GET(self):
                type(self).hits += 1
                self.send_response(502)
                self.end_headers()

            def log_message(self, format, *args):
                pass

        proxy = server.ThreadingHTTPServer(('127.0.0.1', 0), Proxy)
        proxy_thread = threading.Thread(target=proxy.serve_forever, daemon=True)
        proxy_thread.start()
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        proxy_url = f'http://127.0.0.1:{proxy.server_port}'
        env = {
            'http_proxy': proxy_url, 'HTTP_PROXY': proxy_url,
            'https_proxy': proxy_url, 'HTTPS_PROXY': proxy_url,
            'no_proxy': '', 'NO_PROXY': '',
        }
        try:
            with patch.dict(os.environ, env, clear=False):
                found = server.probe_running_desk(httpd.server_port)
            self.assertTrue(found['running'])
            self.assertEqual(found['health']['app'], 'WaveDesk')
            self.assertEqual(Proxy.hits, 0)
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join()
            proxy.shutdown()
            proxy.server_close()
            proxy_thread.join()

    def test_status_cli_and_busy_port_message(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        port = httpd.server_port
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = server.main(['--status', '--port', str(port)])
            payload = json.loads(out.getvalue())
            self.assertEqual(code, 0)
            self.assertTrue(payload['running'])
            self.assertEqual(payload['health']['app'], 'WaveDesk')

            err = io.StringIO()
            with tempfile.TemporaryDirectory() as tmp, patch.object(server, 'WEB_ROOT', Path(tmp)), \
                 patch.object(server, 'ThreadingHTTPServer', side_effect=OSError('Address already in use')), \
                 contextlib.redirect_stderr(err):
                for name in ('index.html', 'app.js', 'style.css'):
                    Path(tmp, name).write_text('asset')
                code = server.main(['--port', str(port)])
            self.assertEqual(code, 1)
            self.assertIn('already running', err.getvalue())
            self.assertIn(f'127.0.0.1:{port}', err.getvalue())
            self.assertIn('do not kill an unknown process', err.getvalue())
            self.assertIn('--stop', err.getvalue())

            quiet = io.StringIO()
            with contextlib.redirect_stdout(quiet):
                self.assertEqual(server.main(['--status', '--port', str(port + 311)]), 1)
            self.assertFalse(json.loads(quiet.getvalue())['running'])
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join()

    def test_open_reuses_already_running_desk(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        port = httpd.server_port
        try:
            out = io.StringIO()
            with tempfile.TemporaryDirectory() as tmp, patch.object(server, 'WEB_ROOT', Path(tmp)), \
                 patch.object(server, 'ThreadingHTTPServer', side_effect=OSError('Address already in use')), \
                 patch.object(server.webbrowser, 'open') as open_browser, \
                 contextlib.redirect_stdout(out):
                for name in ('index.html', 'app.js', 'style.css'):
                    Path(tmp, name).write_text('asset')
                code = server.main(['--open', '--port', str(port)])
            self.assertEqual(code, 0)
            open_browser.assert_called_once_with(f'http://127.0.0.1:{port}/')
            self.assertIn('already running', out.getvalue())
            self.assertIn('Opening the existing desk', out.getvalue())
            self.assertTrue(server.probe_running_desk(port)['running'])
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join()

    def test_stop_shuts_down_confirmed_wavedesk_only(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        port = httpd.server_port
        try:
            self.assertTrue(server.probe_running_desk(port)['running'])
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = server.main(['--stop', '--port', str(port)])
            payload = json.loads(out.getvalue())
            self.assertEqual(code, 0)
            self.assertTrue(payload['stopped'])
            self.assertFalse(payload['running'])
            self.assertIn('stopped', payload['detail'].lower())
            thread.join(timeout=2)
            self.assertFalse(thread.is_alive())
            self.assertFalse(server.probe_running_desk(port)['running'])
        finally:
            if thread.is_alive():
                httpd.shutdown()
                thread.join(timeout=2)
            httpd.server_close()

        class Foreign(server.BaseHTTPRequestHandler):
            hits = 0

            def do_POST(self):
                type(self).hits += 1
                self.send_response(200)
                self.end_headers()

            def do_GET(self):
                body = b'{"ok": true, "app": "other"}'
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                pass

        foreign = server.ThreadingHTTPServer(('127.0.0.1', 0), Foreign)
        foreign_thread = threading.Thread(target=foreign.serve_forever, daemon=True)
        foreign_thread.start()
        try:
            refused = server.request_shutdown(foreign.server_port)
            self.assertFalse(refused['stopped'])
            self.assertIn('not WaveDesk', refused['detail'])
            self.assertEqual(Foreign.hits, 0)
            missing = io.StringIO()
            with contextlib.redirect_stdout(missing):
                self.assertEqual(server.main(['--stop', '--port', str(foreign.server_port + 401)]), 1)
            self.assertFalse(json.loads(missing.getvalue())['stopped'])
        finally:
            foreign.shutdown()
            foreign.server_close()
            foreign_thread.join()

    def test_shutdown_sends_response_before_stopping_server(self):
        order = []
        orig_send = server.Handler.send_json

        def tracking_send(handler, value, status=200):
            if isinstance(value, dict) and value.get('stopping') is True:
                order.append('send')
            return orig_send(handler, value, status)

        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        orig_shutdown = httpd.shutdown

        def tracking_shutdown():
            order.append('shutdown')
            return orig_shutdown()

        httpd.shutdown = tracking_shutdown
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            with patch.object(server.Handler, 'send_json', tracking_send):
                result = server.request_shutdown(httpd.server_port)
            self.assertTrue(result['stopped'])
            self.assertEqual(order[:2], ['send', 'shutdown'])
            thread.join(timeout=2)
            self.assertFalse(thread.is_alive())
        finally:
            if thread.is_alive():
                orig_shutdown()
                thread.join(timeout=2)
            httpd.server_close()

    def test_request_shutdown_treats_truncated_response_as_stopped_if_health_gone(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        port = httpd.server_port
        real_open = server._loopback_opener

        class TruncatingOpener:
            def __init__(self):
                self._inner = real_open()

            def open(self, request, timeout=None):
                url = request.full_url if hasattr(request, 'full_url') else request.get_full_url()
                response = self._inner.open(request, timeout=timeout)
                if str(url).endswith('/shutdown'):
                    # Consume the real shutdown, then pretend the client saw a truncated body.
                    try:
                        response.read()
                    finally:
                        response.close()
                    raise ConnectionResetError('truncated shutdown response')
                return response

        try:
            with patch.object(server, '_loopback_opener', return_value=TruncatingOpener()):
                result = server.request_shutdown(port)
            self.assertTrue(result['stopped'])
            self.assertFalse(result['running'])
            thread.join(timeout=2)
        finally:
            if thread.is_alive():
                httpd.shutdown()
                thread.join(timeout=2)
            httpd.server_close()

    def test_cli_exclusive_lifecycle_flags(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            server.parse_args(['--status', '--stop'])
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            server.parse_args(['--check', '--status'])

    def test_local_ai_failure_is_optional_and_clear(self):
        with patch.object(server.urllib.request, 'build_opener') as opener:
            opener.return_value.open.side_effect = OSError('offline')
            with self.assertRaisesRegex(ValueError, 'feed and prices still work'):
                server.local_recap({'model': 'test'})

    def test_model_installed_matches_exact_and_untagged_base(self):
        models = [{'name': 'qwen3.5:4b'}, {'name': 'llama3.2:latest'}]
        self.assertTrue(server.model_installed(models, 'qwen3.5:4b'))
        self.assertTrue(server.model_installed(models, 'qwen3.5'))
        self.assertFalse(server.model_installed(models, 'qwen3.5:7b'))
        self.assertFalse(server.model_installed(models, 'missing'))
        self.assertFalse(server.model_installed([], 'qwen3.5:4b'))

    def test_probe_local_ai_classifies_ready_missing_and_unreachable(self):
        class FakeResponse:
            def __init__(self, payload):
                self._raw = json.dumps(payload).encode()
            def read(self, _n):
                return self._raw
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False

        with patch.object(server, 'MODEL', 'qwen3.5:4b'), \
             patch.object(server.urllib.request, 'build_opener') as opener:
            opener.return_value.open.return_value = FakeResponse(
                {'models': [{'name': 'qwen3.5:4b'}]})
            ready = server.probe_local_ai(force=True)
        self.assertEqual(ready['status'], 'ready')
        self.assertIn('ready', ready['detail'].lower())

        server.AI_PROBE.update(attempt=0.0, value=None)
        with patch.object(server, 'MODEL', 'qwen3.5:4b'), \
             patch.object(server.urllib.request, 'build_opener') as opener:
            opener.return_value.open.return_value = FakeResponse(
                {'models': [{'name': 'other:1b'}]})
            missing = server.probe_local_ai(force=True)
        self.assertEqual(missing['status'], 'model-missing')
        self.assertIn('ollama pull qwen3.5:4b', missing['detail'])

        server.AI_PROBE.update(attempt=0.0, value=None)
        with patch.object(server.urllib.request, 'build_opener') as opener:
            opener.return_value.open.side_effect = OSError('offline')
            down = server.probe_local_ai(force=True)
        self.assertEqual(down['status'], 'unreachable')
        self.assertIn('feed and prices still work', down['detail'])

    def test_probe_local_ai_is_cached_briefly(self):
        with patch.object(server.urllib.request, 'build_opener') as opener:
            opener.return_value.open.side_effect = OSError('offline')
            first = server.probe_local_ai(force=True)
            second = server.probe_local_ai()
            self.assertEqual(opener.return_value.open.call_count, 1)
            self.assertEqual(first, second)

    def test_start_summary_refuses_quickly_when_local_ai_unavailable(self):
        readiness = {'status': 'unreachable', 'model': 'test-model',
                     'detail': 'Optional local AI unavailable. Start Ollama and install model test-model. '
                               'The feed and prices still work.', 'checkedAt': 'now'}
        with patch.object(server, 'probe_local_ai', return_value=readiness) as probe, \
             patch.object(server.threading, 'Thread') as thread:
            payload = server.start_summary()
        probe.assert_called_once_with(force=True)
        thread.assert_not_called()
        self.assertEqual(payload['status'], 'error')
        self.assertEqual(payload['error'], readiness['detail'])
        self.assertEqual(payload['localAI']['status'], 'unreachable')
        self.assertFalse(server.SUMMARY_LOCK.locked())

    def test_summary_payload_includes_local_ai_readiness(self):
        readiness = {'status': 'ready', 'model': 'configured', 'detail': 'ok', 'checkedAt': 'now'}
        with patch.object(server, 'probe_local_ai', return_value=readiness):
            payload = server.summary_payload()
        self.assertEqual(payload['status'], 'idle')
        self.assertEqual(payload['localAI'], readiness)

    def test_summary_payload_rereads_after_blocking_probe(self):
        readiness = {'status': 'ready', 'model': 'configured', 'detail': 'ok', 'checkedAt': 'now'}

        def probe_then_start(**_kwargs):
            with server.LOCK:
                server.SUMMARY.update(status='running', error='', localAI=readiness)
            return readiness

        with patch.object(server, 'probe_local_ai', side_effect=probe_then_start):
            payload = server.summary_payload()
        self.assertEqual(payload['status'], 'running')
        self.assertEqual(payload['localAI'], readiness)

    def test_profile_does_not_guess_from_partial_handle(self):
        def fake(url, ttl):
            return {'data': {'artists': [{'name':'0xQuanFan'}]}, 'fetchedAt': None, 'stale': False, 'error': ''}
        with patch.object(server, 'cached', side_effect=fake), patch.object(server, 'HANDLE', '0xQuan'):
            self.assertIsNone(server.wave()['profile'])

    def test_profile_is_opt_in_and_exact(self):
        def fake(url, ttl):
            return {'data': {'artists': [{'name': 'Artist', 'twitterHandle': '@Artist'}]},
                    'fetchedAt': None, 'stale': False, 'error': ''}
        with patch.object(server, 'cached', side_effect=fake):
            with patch.object(server, 'HANDLE', ''):
                self.assertIsNone(server.wave()['profile'])
            with patch.object(server, 'HANDLE', 'artist'):
                self.assertEqual(server.wave()['profile']['name'], 'Artist')

    def test_summary_uses_configured_local_model_and_creates_drafts(self):
        facts = {'battles': [{'title': 'Song vs Other', 'result': 'Winner: Song', 'handles': ['@Artist']}],
                 'events': [], 'fetchedAt': 'today', 'updatedAt': 'today', 'stale': True}
        server.SUMMARY_LOCK.acquire()
        with patch.object(server, 'wave', return_value=facts), \
             patch.object(server, 'MODEL', 'configured-model'), \
             patch.object(server, 'local_recap', return_value={'message': {'content': 'Cached result: @Artist wins.'}}) as recap:
            server.summary_worker()
        self.assertEqual(recap.call_args.args[0]['model'], 'configured-model')
        self.assertTrue(server.SUMMARY['sources']['stale'])
        self.assertEqual(server.SUMMARY['status'], 'ready')
        self.assertTrue(server.SUMMARY['drafts'])
        self.assertFalse(server.SUMMARY_LOCK.locked())

    def test_coin_id_cannot_be_a_url(self):
        with self.assertRaises(ValueError):
            server.prices('http://localhost/')

    def test_handles_require_valid_source_and_exact_wallet(self):
        self.assertEqual(server.x_handle('https://x.com/Artist_1'), '@Artist_1')
        self.assertIsNone(server.x_handle('Artist One @Other'))
        self.assertIsNone(server.x_handle('https://evil.example/Artist'))
        handles = server.artist_handles([{'wallet':'one', 'twitterHandle':'Artist'},
                                         {'wallet':'two', 'twitterHandle':'First'},
                                         {'wallet':'two', 'twitterHandle':'Conflicting'}])
        self.assertNotIn('two', handles)
        row = {'artist1': {'name':'Song', 'wallet':'one'}, 'artist2': {'name':'Other', 'wallet':'unknown'}, 'type':'quick'}
        result = server.battle(row, handles=handles)
        self.assertEqual(result['handles'], ['@Artist'])
        self.assertIn('Song (@Artist)', result['title'])

    def test_summary_tags_are_source_backed_and_missing_tags_added(self):
        facts = {'battles':[{'handles':['@RealArtist','@Second']}], 'events':[]}
        text = server.tag_summary('@realartist wins. @Invented cheers.', facts)
        self.assertIn('@RealArtist', text)
        self.assertIn('@Second', text)
        self.assertNotIn('@Invented', text)

    def test_x_drafts_fit_and_roundtrip_unicode_and_mentions(self):
        content = ('WaveWarZ @RealArtist & music 🎵 漢字 ' * 30).strip()
        drafts = server.x_drafts(content)
        self.assertGreater(len(drafts), 1)
        for draft in drafts:
            self.assertEqual(urllib.parse.urlsplit(draft['url']).path, '/intent/tweet')
            self.assertLessEqual(sum(1 if ord(c)<128 else 2 for c in draft['text']), 280)
            self.assertEqual(urllib.parse.parse_qs(urllib.parse.urlsplit(draft['url']).query)['text'][0], draft['text'])
        restored = ' '.join(server.re.sub(r'^\(\d+/\d+\) ', '', d['text']) for d in drafts)
        self.assertEqual(restored, content)

    def test_http_origin_and_post_protection(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        base = 'http://127.0.0.1:' + str(httpd.server_port)
        try:
            with urllib.request.urlopen(base + '/health') as res:
                health = json.load(res)
                self.assertEqual(health['port'], httpd.server_port)
                self.assertEqual(health['app'], 'WaveDesk')
                self.assertEqual(health['localAI']['status'], 'unchecked')
            for headers in ({'Origin': 'https://evil.example'}, {'Host': 'evil.example'},
                            {'Sec-Fetch-Site': 'cross-site'}, {'Sec-Fetch-Site': 'same-site'}):
                for method in ('GET', 'POST'):
                    req = urllib.request.Request(base + '/summary', method=method, headers=headers)
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        urllib.request.urlopen(req)
                    self.assertEqual(error.exception.code, 403)
                    error.exception.close()
            with patch.object(server, 'start_summary', return_value={'status': 'running'}):
                for headers in ({'Origin': base}, {}):
                    req = urllib.request.Request(base + '/summary', data=b'', headers=headers)
                    with urllib.request.urlopen(req) as res:
                        self.assertEqual(res.status, 202)
            for headers in ({'Origin': 'https://evil.example'}, {'Host': 'evil.example'},
                            {'Sec-Fetch-Site': 'cross-site'}):
                req = urllib.request.Request(base + '/shutdown', data=b'', headers=headers)
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(req)
                self.assertEqual(error.exception.code, 403)
                error.exception.close()
            self.assertTrue(server.probe_running_desk(httpd.server_port)['running'])
            with tempfile.TemporaryDirectory() as tmp, patch.object(server, 'WEB_ROOT', Path(tmp)):
                for name, mime in (('index.html', 'text/html'), ('app.js', 'text/javascript'), ('style.css', 'text/css')):
                    Path(tmp, name).write_text('test asset')
                    with urllib.request.urlopen(base + '/' + name) as res:
                        self.assertEqual(res.headers.get_content_type(), mime)
                        self.assertEqual(res.read(), b'test asset')
                for path in ('/server.py', '/../server.py', '/%2e%2e/server.py', '/web/index.html'):
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        urllib.request.urlopen(base + path)
                    self.assertEqual(error.exception.code, 404)
                    error.exception.close()
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join()

if __name__ == '__main__':
    unittest.main()
