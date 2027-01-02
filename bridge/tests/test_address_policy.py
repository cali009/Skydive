"""F-04/F-13: no key, picture, task text or speech leaves for an address nobody approved.

The rules are checked in model_config.checked, before a client is made: for the address a window saved, one the
login shell gave, or one set in the environment, and for HTTP as well as WebSocket connections. The tests below
name each refused case, and the guards around redirects and system proxies that keep an approved address approved.
"""

import asyncio
import contextlib
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import ModuleType, SimpleNamespace

import pytest
from openskydive_bridge import (
    doctor,
    live_gemini,
    model_config,
    model_proxy,
    real_agent,
    voice_proxy,
    ws_connect,
)
from openskydive_bridge.messages import sentence_of
from openskydive_bridge.model_config import ConfigError, from_env, gateway, resolve
from openskydive_bridge.openjiuwen_shapes import AgentFailed

CUSTOM = "OPENSKYDIVE_API_BASE"
SERVER = "OPENSKYDIVE_SERVER_URL"
GEMINI = "OPENSKYDIVE_GEMINI_URL"
GATEWAY = "OPENSKYDIVE_GATEWAY_URL"
KEY = "OPENSKYDIVE_API_KEY"
LOOPBACK = ["http://localhost:20128/v1", "http://LOCALHOST:20128/v1", "http://127.0.0.1:18094/v1",
            "http://127.0.0.2:8000/v1", "http://[::1]:8000/v1", "http://[::ffff:127.0.0.1]:8000/v1"]
REMOTE_HTTPS = ["https://llm.example/v1", "https://llm.example:8443/v1", "https://192.168.1.5:8000/v1"]
# A name that looks like this computer but is not one of its addresses must never get a key or a picture.
LOOK_ALIKES = ["http://localhost.example.com/v1", "https://localhost.example.com/v1",
               "http://127.0.0.1.example.com/v1", "https://127.0.0.1.example.com/v1",
               "http://localhost./v1", "http://127.0.0.1./v1", "http://127.1/v1",
               "http://2130706433/v1", "http://0x7f000001/v1", "https://loc\u0430lhost/v1",
               "http://127.000.000.1/v1", "http://[::ffff:127.999.999.999]/v1",
               "http://my-localhost.example/v1", "https://::ffff:127.0.0.1.evil.example/v1"]


def custom(address, **more):
    return {"OPENSKYDIVE_PROVIDER": "custom", "OPENSKYDIVE_MODEL": "m", CUSTOM: address, **more}


def refused(env, variable):
    with pytest.raises(ConfigError) as error:
        from_env(env)
    assert variable in str(error.value)
    assert "secret" not in str(error.value)
    assert getattr(sentence_of(error.value), "code", None) == "failed.badAddress"


@pytest.mark.parametrize("address", LOOPBACK)
def test_a_server_on_this_computer_still_works_over_http(address):
    settings = from_env(custom(address))
    assert (settings.api_base, settings.no_redirects) == (address, True)
    assert from_env(custom(address, **{KEY: "sk-secret"})).api_key_env == KEY
    assert model_config.on_this_computer(address)


@pytest.mark.parametrize("address", REMOTE_HTTPS)
def test_a_remote_custom_server_needs_https(address):
    settings = from_env(custom(address))
    assert (settings.api_base, settings.no_redirects) == (address, True)
    assert settings.api_key_env is None


@pytest.mark.parametrize("address", ["http://llm.example/v1", "http://10.0.0.5:8000/v1",
                                   "http://192.168.1.5:8000/v1", "ftp://127.0.0.1/v1", "llm.example/v1", "https://"])
def test_a_plain_http_remote_or_schemeless_address_is_refused_before_any_request(address):
    refused(custom(address), CUSTOM)


@pytest.mark.parametrize("address", LOOK_ALIKES)
def test_a_look_alike_host_is_refused(address):
    refused(custom(address), CUSTOM)
    with pytest.raises(ConfigError, match=GATEWAY):
        gateway({GATEWAY: address}, GATEWAY)


@pytest.mark.parametrize("address", ["https://name:secret@llm.example/v1", "https://user@llm.example/v1",
                                   "https://:secret@llm.example/v1", "https://llm.example/v1?key=secret",
                                   "https://llm.example/v1?", "https://llm.example/v1#secret",
                                   "https://llm.example/v1#", "https://llm.example:port/v1",
                                   "https://llm.example:65536/v1", "https://llm%2eexample/v1",
                                   "https://llm.example\\@elsewhere/v1", "https://llm.example/v1\nX",
                                   "https://llm.example/v1 with a space"])
def test_credentials_queries_fragments_and_bad_ports_are_refused(address):
    refused(custom(address), CUSTOM)


@pytest.mark.parametrize("provider", ["ollama", "lmstudio"])
def test_a_saved_address_for_a_server_without_a_key_is_checked_too(provider):
    for address in LOOPBACK + REMOTE_HTTPS:
        assert resolve(provider, "m", {SERVER: address}).api_base == address
    for address in ["http://gpu.example.com/v1", "https://localhost.example.com/v1",
                    "https://name:secret@gpu.example.com/v1", "https://gpu.example.com/v1?key=secret"]:
        with pytest.raises(ConfigError, match=SERVER):
            resolve(provider, "m", {SERVER: address})


def test_an_environment_override_is_checked_before_any_client_is_built(monkeypatch):
    monkeypatch.setattr(real_agent.model_proxy, "give_to", lambda _: pytest.fail("a client was built for an unapproved address"))
    for address in ["http://llm.example/v1", "https://localhost.example.com/v1", "https://me:secret@llm.example/v1"]:
        refused(custom(address, **{KEY: "sk-secret"}), CUSTOM)
        assert real_agent.RealAgent(custom(address)).judge is None


def test_the_setup_check_names_a_refused_address_and_sends_nothing():
    def never(*_):
        raise AssertionError("a request was sent for an unapproved address")

    for address in ["http://llm.example/v1", "https://localhost.example.com/v1"]:
        result = doctor.probe(True, custom(address, **{KEY: "sk-secret"}), lambda name: ModuleType(name), never)
        assert result.model is not None and CUSTOM in result.model and "https://" in result.model
        assert result.ping is None


@pytest.mark.parametrize("url", ["wss://relay.example/ws/live", "ws://127.0.0.1:18521/ws/live", "ws://localhost:18521/ws"])
def test_a_gateway_websocket_that_keeps_the_rules_is_allowed(url):
    assert live_gemini.address({GEMINI: url}) == url
    assert gateway({GEMINI: url}, GEMINI, ("wss", "ws")) == url


@pytest.mark.parametrize("url", ["ws://relay.example/ws", "wss://localhost.example.com/ws",
                                "wss://127.0.0.1.evil.example/ws", "ws://127.1/ws", "ws://localhost./ws",
                                "wss://me:secret@relay.example/ws", "wss://relay.example/ws?key=1",
                                "wss://relay.example/ws#key", "https://127.0.0.1/ws"])
async def test_a_websocket_that_would_show_the_key_or_speech_is_refused_before_a_dial(url, monkeypatch):
    async def connect(*args, **kwargs):
        raise AssertionError("dialled")

    monkeypatch.setattr(live_gemini, "connect", connect)
    with pytest.raises(ConfigError, match=GEMINI) as error:
        await live_gemini.GeminiLive({"GEMINI_API_KEY": "k", GEMINI: url}).open("", (), None)
    assert getattr(sentence_of(error.value), "code", None) == "failed.badAddress"
    assert "secret" not in str(error.value)


@pytest.mark.parametrize("variable, secure, plain", [(GATEWAY, "https", "http"), (GEMINI, "wss", "ws")])
def test_a_gateway_variable_keeps_the_same_scheme_and_host_rules(variable, secure, plain):
    assert gateway({variable: f"{secure}://relay.example/v1"}, variable, (secure, plain)) == f"{secure}://relay.example/v1"
    assert gateway({variable: f"{plain}://127.0.0.1:9/v1"}, variable, (secure, plain)) == f"{plain}://127.0.0.1:9/v1"
    for address in [f"{plain}://relay.example/v1", f"{secure}://localhost.example.com/v1",
                    f"{secure}://me:secret@relay.example/v1", f"{secure}://relay.example/v1?key=1"]:
        with pytest.raises(ConfigError, match=variable):
            gateway({variable: address}, variable, (secure, plain))


def test_a_chosen_address_has_a_client_that_follows_no_redirect():
    class Client:
        def _build_async_openai_client(self):
            return SimpleNamespace(_client=SimpleNamespace(follow_redirects=True, _mounts={"https://": object()}))

    for settings in (from_env(custom("https://llm.example/v1")),
                     from_env(custom("http://127.0.0.1:9/v1")),
                     from_env({"OPENSKYDIVE_PROVIDER": "openai", "OPENAI_API_KEY": "k", GATEWAY: "https://gateway.example/v1"})):
        client = Client()
        real_agent._reach(client, settings.api_base, settings.no_redirects)
        made = client._build_async_openai_client()
        assert made._client.follow_redirects is False
        assert bool(made._client._mounts) is not model_config.on_this_computer(settings.api_base)


def test_the_check_of_a_chosen_address_follows_no_redirect_either():
    for address in ["https://llm.example/v1", "http://127.0.0.1:9/v1"]:
        settings = from_env(custom(address))
        seen = []

        def send(request, _timeout, seen=seen):
            seen.append(request)
            return b"{}"

        doctor._ping(settings, custom(address), send)
        assert len(seen) == 1 and seen[0].through_gateway is True


def test_a_client_that_cannot_be_kept_off_a_loopback_proxy_is_refused():
    with pytest.raises(AgentFailed) as error:
        real_agent._reach(object(), "http://127.0.0.1:9/v1", False)
    assert getattr(sentence_of(error.value), "code", None) == "failed.addressUnsure"
    with pytest.raises(AgentFailed, match="OPENSKYDIVE_GATEWAY_URL"):
        real_agent._reach(object(), "https://gateway.example", True)


def test_a_loopback_address_is_given_no_proxy_by_either_client(monkeypatch):
    monkeypatch.setattr(model_proxy, "getproxies", lambda: {"all": "http://proxy.example:3128", "https": "http://proxy.example:3128"})
    monkeypatch.setattr(model_proxy, "proxy_bypass", lambda host: False)
    urls = SimpleNamespace(get_proxy_url=lambda address: None, get_global_proxy_url=None)
    model_proxy.give_to(urls)
    assert urls.get_global_proxy_url("http://127.0.0.1:20128/v1") is None
    assert urls.get_global_proxy_url("https://llm.example/v1") == "http://proxy.example:3128"
    assert voice_proxy.proxy_for("ws://127.0.0.1:18521/ws/live") is None
    assert voice_proxy.proxy_for("ws://localhost:18521/ws/live") is None


def test_a_websocket_dial_cannot_be_redirected_to_another_address():
    class Dialing:
        def process_redirect(self, _):
            return "wss://elsewhere.example/ws"

        def handle_redirect(self, _):
            return "ws://elsewhere.example/ws"

    dialing = ws_connect.without_redirects(Dialing())
    with pytest.raises(ConnectionError, match="redirected"):
        dialing.process_redirect(None)
    with pytest.raises(ConnectionError, match="redirected"):
        dialing.handle_redirect(None)
    error = OSError("moved")
    assert dialing.process_redirect(error) is error


async def test_the_gemini_dial_replaces_its_redirect_hooks(monkeypatch):
    async def connect(*_args, **_kwargs):
        raise OSError("no server")

    called = []
    monkeypatch.setattr("websockets.connect", connect)
    monkeypatch.setattr(live_gemini, "without_redirects", lambda dialing: (called.append(dialing), dialing)[1])
    with pytest.raises(ConnectionError):
        await live_gemini._dial({"GEMINI_API_KEY": "k"}, "ws://127.0.0.1:9/ws", live_gemini.DEFAULT_MODEL)
    assert len(called) == 1


SERVERS = []


class Server(HTTPServer):
    def __init__(self, status, headers=None):
        self.seen, self.status, self.headers = [], status, headers or {}
        super().__init__(("127.0.0.1", 0), Answer)
        self.serving = threading.Thread(target=self.serve_forever, args=(0.01,), daemon=True)
        self.serving.start()
        SERVERS.append(self)

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"


class Answer(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.server.seen.append((self.path, dict(self.headers)))
        self.send_response(self.server.status)
        for name, value in self.server.headers.items():
            self.send_header(name, value)
        body = json.dumps({"choices": [{"message": {"content": "OK"}}]}).encode()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


@pytest.fixture(autouse=True)
def servers():
    yield
    while SERVERS:
        SERVERS.pop().close()


def close(server):
    server.shutdown()
    server.serving.join()
    server.server_close()


def ask(env, stream=False):
    model = real_agent.RealAgent(env)._model(from_env(env))

    async def once():
        with contextlib.suppress(Exception):
            if stream:
                async for _ in model.stream("Hello", timeout=5):
                    pass
            else:
                await model.invoke("Hello", timeout=5)

    asyncio.run(once())


@pytest.mark.parametrize("stream", [False, True])
def test_a_custom_request_goes_no_further_than_the_address_that_was_approved(stream):
    pytest.importorskip("computer_use_agent")
    other = Server(200)
    approved = Server(307, {"Location": other.url + "/taken"})
    try:
        env = custom(approved.url, **{KEY: "sk-secret"})
        ask(env, stream)
        assert approved.seen and "sk-secret" in str(approved.seen[0][1]) and other.seen == []
    finally:
        close(approved)
        close(other)


def test_a_loopback_custom_server_is_reached_past_a_system_proxy(monkeypatch):
    pytest.importorskip("computer_use_agent")
    proxy, approved = Server(200), Server(200)
    for name in ("http_proxy", "HTTP_PROXY", "https_proxy", "ALL_PROXY"):
        monkeypatch.setenv(name, proxy.url)
    monkeypatch.setenv("NO_PROXY", "kept.example")
    try:
        env = custom(approved.url + "/v1")
        ask(env, False)
        assert doctor._ping(from_env(env), env, doctor.send_request).ok
        assert approved.seen and proxy.seen == []
    finally:
        close(approved)
        close(proxy)
