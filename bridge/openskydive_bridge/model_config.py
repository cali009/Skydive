"""Which model endpoint to use, worked out from names alone.

Keys are never read here: settings name the variable that holds the key.
"""

import ipaddress
import json
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Mapping, TypedDict
from urllib.parse import urlsplit

from .messages import Message

DEFAULT_PROVIDER = "openrouter"
DEFAULT_MODEL = "qwen/qwen4-35b-a3b"
PROVIDER_VARIABLE = "OPENSKYDIVE_PROVIDER"
MODEL_VARIABLE = "OPENSKYDIVE_MODEL"
CUSTOM_BASE_VARIABLE = "OPENSKYDIVE_API_BASE"
CUSTOM_KEY_VARIABLE = "OPENSKYDIVE_API_KEY"
# Another address for a provider that needs no key (Ollama, LM Studio): the app sets it from Settings.
SERVER_VARIABLE = "OPENSKYDIVE_SERVER_URL"
GATEWAY_VARIABLE = "OPENSKYDIVE_GATEWAY_URL"
MAX_TOKENS_VARIABLE = "OPENSKYDIVE_MAX_TOKENS"
# Each call's output limit. Unset, OpenRouter reserves the model's maximum against the balance,
# so a small balance fails every call; one step of computer use needs far less.
MAX_OUTPUT_TOKENS = 8192
# Most providers are reached through their OpenAI-compatible endpoint.
CLIENT_PROVIDER = "OpenAI"
# OpenRouter caches an Anthropic model's prompt only where the request marks it with cache_control. openJiuwen's
# OpenAI client adds the marks (the last tool, the first message, the end of the prefix shared with the previous
# call and the last message) once told the endpoint is OpenRouter; without it no mark is sent and no call hits.
OPENROUTER_PROFILE = "openrouter"
# The model makers whose models openJiuwen marks there (its OPENROUTER_EXPLICIT_PROMPT_CACHING_PROVIDERS). Other
# models get no profile: openJiuwen would only log a warning on every call that it adds no marks for them.
_OPENROUTER_CACHED_MAKERS = frozenset({"anthropic", "qwen"})
_DIALECTS = {"openrouter": OPENROUTER_PROFILE, "deepseek": "deepseek"}
# Provider google is reached through gemini_client.GeminiOpenAIClient, openJiuwen's OpenAI client that sends each
# tool call's thought signature back: Gemini 3 and 4 refuse the next call without it (issue 240).
GEMINI_CLIENT = "GeminiOpenAI"
# A person's ChatGPT plan, through chatgpt_client.ChatGPTClient. Its token comes from the app (plan_access.py) and goes to this
# address alone: no gateway, no other server and no key.
CHATGPT = "chatgpt"
CHATGPT_CLIENT = "ChatGPTPlan"
CHATGPT_BASE = "https://api.openai.com/v1"
CHATGPT_EFFORT = "low"
CHATGPT_TOKEN_VARIABLE = "OPENSKYDIVE_CHATGPT_TOKEN"  # for the setup check alone: a task asks the app for its token (plan_access.py)
# Provider anthropic is reached through openJiuwen's Anthropic client (the Messages API), which marks the
# tools, the system prompt and the conversation for prompt caching: each step's call then reads the long
# unchanged prefix from the cache.
ANTHROPIC_CLIENT = "Anthropic"
# That client sends each signed thinking block back. A block stays valid only while everything before it
# is unchanged, and computer-use rewrites earlier tool replies before each call (it drops older
# screenshots and cuts older trees short), so on the models that check this the next call is refused.
# With this setting the API drops the outdated blocks instead and the call goes on; the model thinks
# again where they were. It needs adaptive thinking, which these models use anyway.
THINKING_BINDING_BETA = "thinking-binding-controls-2026-08-01"
DROP_OUTDATED_THINKING = {"type": "adaptive", "block_binding": {"prefix_mismatch_behavior": "drop_block"}}
# Claude models from 5.1 on (Opus 5.5, Sonnet 5.5, Haiku 5.5, Fable 5.1 and later) check it.
_CHECKS_THINKING_FROM = (5, 1)
# claude-<family>-<major>[-<minor>], then the end or a date, a snapshot or a context suffix. Names it does not
# parse (aliases such as claude-sonnet-latest, other naming schemes) get no setting; failure.py then names the
# cause if the API refuses a call.
_CLAUDE_VERSION = re.compile(r"^claude-[a-z]+-(\d+)(?:-(\d{1,2}))?(?:$|[-@\[])")


class _Listed(TypedDict):
    id: str
    name: str
    address: str | None
    keyVariable: str | None
    keyPage: str | None


# The one list of providers. The app's Rust core and its windows read the same file.
_LISTED: list[_Listed] = json.loads(Path(__file__).with_name("providers.json").read_text(encoding="utf-8"))
# provider -> (address, variable that holds its key or None when it needs none)
_PROVIDERS: Mapping[str, tuple[str, str | None]] = {
    listed["id"]: (listed["address"], listed["keyVariable"]) for listed in _LISTED if listed["address"] is not None
}
CUSTOM = "custom"
# Every variable that may hold a model key the bridge is given.
KEY_VARIABLES = ("DASHSCOPE_API_KEY", "OPENSKYDIVE_LIVE_CHAT_API_KEY", CHATGPT_TOKEN_VARIABLE, *(key for listed in _LISTED if (key := listed["keyVariable"]) is not None))


class ConfigError(ValueError):
    """The model settings cannot be used as they are."""


class MissingKey(ConfigError):
    """A variable the chosen provider needs is not set."""

    def __init__(self, variable: str, fix: str):
        super().__init__(fix)
        self.variable = variable


class UnknownProvider(ConfigError):
    def __init__(self, provider: str):
        known = ", ".join([*_PROVIDERS, CUSTOM])
        super().__init__(Message("failed.unknownProvider", provider=repr(provider), known=known))


@dataclass(frozen=True)
class ModelSettings:
    api_base: str
    api_key_env: str | None
    model: str
    client_provider: str = CLIENT_PROVIDER
    max_tokens: int = MAX_OUTPUT_TOKENS
    endpoint_profile: str | None = None
    through_gateway: bool = field(default=False, compare=False)
    # An address the person chose (custom server, server for a provider without a key, or a gateway): its client must
    # not follow a redirect away from it, and its check must not either. Listed provider addresses keep their own
    # behaviour. Not part of what two settings are compared by.
    no_redirects: bool = field(default=False, compare=False)
    marks_caching: bool = field(default=True, compare=False)
    # The provider chosen (a key of _PROVIDERS, or CUSTOM), for what only it understands (reasoning_request); not
    # read from the address, which a relay may change. Not part of what two settings are compared by.
    provider: str = field(default="", compare=False)


def checks_thinking_history(model: str) -> bool:
    """Whether this Anthropic model refuses a thinking block sent back after earlier messages changed."""
    found = _CLAUDE_VERSION.match(model.strip().lower())
    return bool(found) and (int(found[1]), int(found[2] or 0)) >= _CHECKS_THINKING_FROM


def _openrouter_caches(model: str) -> bool:
    """Whether openJiuwen marks this OpenRouter model's prompt for caching: maker/model, read as it reads it."""
    maker, slash, _ = model.partition("/")
    return bool(slash) and maker.lstrip("~").lower() in _OPENROUTER_CACHED_MAKERS


def _is_set(env: Mapping[str, str], variable: str) -> bool:
    return bool((env.get(variable) or "").strip())


# A plain DNS name (lower case already in urlsplit's hostname), with no trailing dot, no IDN and no encoded characters.
_HOSTNAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*", re.IGNORECASE)
# IPv6 literals arrive in brackets; urlsplit takes the brackets off before giving us the hostname.
_IPV6 = re.compile(r"[0-9a-f:.]+", re.IGNORECASE)


def _literal_host(host: str) -> tuple[str, bool]:
    """The host as it was written, and whether it is a loopback address. ValueError for a look-alike or an
    ambiguous name: a client may read short numeric forms such as 127.1 as this computer, so they are refused
    rather than guessed at. Only localhost, 127.0.0.0/8, ::1 and IPv4-mapped loopback count as here."""
    if not host or not host.isascii():
        raise ValueError
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None:
        return host, (getattr(address, "ipv4_mapped", None) or address).is_loopback
    name = host.lower()
    if name == "localhost":
        return name, True
    if ((":" in host and not _IPV6.fullmatch(host)) or (":" not in host and not _HOSTNAME.fullmatch(host))
            or "localhost" in name or name.startswith(("127.", "0x7f", "0177.", "::1", "::ffff:127."))
            or name == "127" or name.replace(".", "").isdigit()):
        raise ValueError
    return name, False


def _loopback(host: str) -> bool:
    try:
        return _literal_host(host)[1]
    except ValueError:
        return False


def checked(env: Mapping[str, str], variable: str,
            schemes: tuple[str, str] = ("https", "http")) -> str | None:
    """The address in `variable`, checked before anything is sent to it. None when it is unset or empty. A remote
    server needs the secure scheme; the plain one is only for a loopback address (OmniRoute and other relays on
    this computer). Credentials, queries, fragments, look-alike hosts and unreadable ports are refused."""
    address = (env.get(variable) or "").strip()
    if not address:
        return None
    secure, plain = schemes
    try:
        if (not address.isascii() or "\\" in address or "?" in address or "#" in address
                or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in address)):
            raise ValueError
        parts = urlsplit(address)
        _ = parts.port  # a port must be a number in range
        if (parts.username is not None or parts.password is not None or "@" in parts.netloc
                or "%" in parts.netloc):
            raise ValueError
        _, here = _literal_host(parts.hostname or "")
        if not (parts.scheme == secure or parts.scheme == plain and here):
            raise ValueError
    except ValueError:
        raise ConfigError(Message("failed.badAddress", variable=variable, secure=secure, plain=plain)) from None
    return address


def gateway(env: Mapping[str, str], variable: str = GATEWAY_VARIABLE,
            schemes: tuple[str, str] = ("https", "http")) -> str | None:
    return checked(env, variable, schemes)


def _custom(model: str, env: Mapping[str, str]) -> ModelSettings:
    address = checked(env, CUSTOM_BASE_VARIABLE)
    if address is None:
        raise MissingKey(CUSTOM_BASE_VARIABLE, Message("failed.noAddress", variable=CUSTOM_BASE_VARIABLE))
    key_env = CUSTOM_KEY_VARIABLE if _is_set(env, CUSTOM_KEY_VARIABLE) else None
    return ModelSettings(api_base=address, api_key_env=key_env, model=model, no_redirects=True)


def resolve(provider: str, model: str, env: Mapping[str, str]) -> ModelSettings:
    if provider.strip().lower() == CHATGPT:
        return ModelSettings(api_base=CHATGPT_BASE, api_key_env=None, model=model, provider=CHATGPT, client_provider=CHATGPT_CLIENT)
    return replace(_resolve(provider, model, env), provider=provider.strip().lower())


def _resolve(provider: str, model: str, env: Mapping[str, str]) -> ModelSettings:
    name = provider.strip().lower()
    if name == CUSTOM:
        return _custom(model, env)
    if name not in _PROVIDERS:
        raise UnknownProvider(provider)
    api_base, key_env = _PROVIDERS[name]
    if key_env is None:
        given = checked(env, SERVER_VARIABLE) or api_base
        return ModelSettings(api_base=given, api_key_env=None, model=model, no_redirects=True)
    address = gateway(env)
    if not _is_set(env, key_env):
        raise MissingKey(key_env, Message("failed.setKey", variable=key_env, provider=name))
    settings = ModelSettings(api_base=api_base, api_key_env=key_env, model=model)
    if name == "anthropic":
        settings = replace(settings, client_provider=ANTHROPIC_CLIENT)
    elif name == "google":
        settings = replace(settings, client_provider=GEMINI_CLIENT)
    elif name == "openrouter" and _openrouter_caches(model):
        settings = replace(settings, endpoint_profile=OPENROUTER_PROFILE)
    if address is None:
        return settings
    return replace(settings, api_base=address, through_gateway=True, no_redirects=True,
                   endpoint_profile=settings.endpoint_profile or _DIALECTS.get(name),
                   marks_caching=settings.endpoint_profile is not None)


def on_this_computer(address: str) -> bool:
    """Whether this address is a server on this computer, so no proxy may carry its traffic elsewhere."""
    try:
        return _loopback(urlsplit(address).hostname or "")
    except ValueError:
        return False


def from_env(env: Mapping[str, str]) -> ModelSettings:
    """Settings chosen by OPENSKYDIVE_PROVIDER and OPENSKYDIVE_MODEL."""
    provider = (env.get(PROVIDER_VARIABLE) or "").strip() or DEFAULT_PROVIDER
    model = (env.get(MODEL_VARIABLE) or "").strip() or DEFAULT_MODEL
    return replace(resolve(provider, model, env), max_tokens=_max_tokens(env))


# gpt-<major>[.<minor>], then a name, a date or the end; a fine-tuned model has ft: before it and :<owner> after it.
_GPT_VERSION = re.compile(r"^(?:ft:)?gpt-(\d+(?:\.\d+)?)(?:[-:]|$)")
# From this version on, OpenAI's Chat Completions refuses tools unless reasoning is off (its migrate-to-responses guide,
# read 2026-12-24). Some of these models cannot turn it off (GPT-6.1 Sol, GPT-6 Astra): they need the Responses API.
_TOOLS_WITHOUT_REASONING_FROM = (5, 4)


def for_provider(settings: ModelSettings, request: Mapping[str, object]) -> dict[str, object]:
    """A Chat Completions request with the output limit named, and reasoning off, where the model's provider needs it."""
    if settings.provider != "openai":
        return dict(request)
    asked = {("max_completion_tokens" if name == "max_tokens" else name): value for name, value in request.items()}
    found = _GPT_VERSION.match(settings.model.strip().lower())
    if found and tuple(int(part) for part in found[1].split(".")) >= _TOOLS_WITHOUT_REASONING_FROM:
        asked["reasoning_effort"] = "none"
    return asked


REASONING_VARIABLE = "OPENSKYDIVE_REASONING"
# OpenRouter's one reasoning setting for every model it serves (its "reasoning" request field).
REASONING_EFFORTS = frozenset({"none", "minimal", "low", "medium", "high", "xhigh"})
# What an OpenRouter model is asked with nothing set, where that was measured to be faster and as good: the effort, and the
# hosts to try first. Every other model has its own defaults. A bare "PrimeIntellect" leaves its price tier to OpenRouter,
# in practice mostly flex (half price, slower); "primeintellect/fp8" is the standard one.
FAST: Mapping[str, tuple[str, str]] = {"qwen/qwen4-35b-a3b": ("minimal", "primeintellect/fp8,Inworld,DeepInfra")}
NOTHING_ASKED = ("", "")


def reasoning_request(settings: ModelSettings, env: Mapping[str, str]) -> dict[str, dict[str, str]]:
    """The reasoning effort to ask of the model, from OPENSKYDIVE_REASONING: through OpenRouter's own field, the same
    for every model it serves. Unset asks what ``FAST`` has for the model; "default" or an unknown value asks nothing; other
    providers are asked nothing (direct Anthropic keeps its thinking settings). A ChatGPT plan's address takes the same field."""
    match settings.provider:
        case "openrouter":
            usual = FAST.get(settings.model, NOTHING_ASKED)[0]
        case "chatgpt":
            usual = CHATGPT_EFFORT
        case _:
            return {}
    effort = ((env.get(REASONING_VARIABLE) or "").strip() or usual).lower()
    return {"reasoning": {"effort": effort}} if effort in REASONING_EFFORTS else {}


HOSTS_VARIABLE = "OPENSKYDIVE_HOSTS"


def routing_request(settings: ModelSettings, env: Mapping[str, str]) -> dict[str, dict[str, dict[str, list[str]]]]:
    """Which of OpenRouter's hosts to try first, from OPENSKYDIVE_HOSTS (names with commas between them), else from ``FAST``;
    it goes on to its others when none of them answers, and "default" names none. Hosts differ several times over in how
    fast they answer."""
    named = (env.get(HOSTS_VARIABLE) or "").strip() or FAST.get(settings.model, NOTHING_ASKED)[1]
    hosts = [host.strip() for host in named.split(",") if host.strip() and host.strip().lower() != "default"]
    return {"extra_body": {"provider": {"order": hosts}}} if hosts and settings.provider == "openrouter" else {}


def _max_tokens(env: Mapping[str, str]) -> int:
    try:
        value = int((env.get(MAX_TOKENS_VARIABLE) or "").strip())
    except ValueError:
        return MAX_OUTPUT_TOKENS
    return value if value > 0 else MAX_OUTPUT_TOKENS
