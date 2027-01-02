//! The addresses of servers the app may hand a key, speech, pictures or task text to.
//!
//! A remote server needs `https://`; `http://` is only for a server on this computer (OmniRoute and other local
//! relays). The bridge checks the same rules before it builds a client (`model_config.checked`), so an address in
//! the settings file, one from the login shell and one set in the environment all go through a checked address.

use std::net::IpAddr;

use crate::said::Said;

/// Why an address cannot be used: one of the bridge's own sentences (`messages.json`), so a page can translate it.
pub fn refused(variable: &str) -> Said {
    said!("failed.badAddress", variable = variable, secure = "https", plain = "http")
}

/// The address as it was written, checked before a key or a request is handed to the bridge.
pub fn checked(address: &str, variable: &str) -> Result<(), Said> {
    if acceptable(address.trim()) { Ok(()) } else { Err(refused(variable)) }
}

/// Whether a literal host is shaped like a plain DNS name or an IPv6 literal. No IDN, encoded characters, empty
/// labels or trailing dots: a host is read the same way here, in the bridge and in the Settings form.
fn shaped(name: &str, bracketed: bool) -> bool {
    if bracketed || name.contains(':') {
        return !name.is_empty() && name.bytes().all(|byte| byte.is_ascii_hexdigit() || byte == b':' || byte == b'.');
    }
    name.split('.').all(|label| {
        !label.is_empty()
            && label.len() <= 63
            && !label.starts_with('-')
            && !label.ends_with('-')
            && label.bytes().all(|byte| byte.is_ascii_alphanumeric() || byte == b'-')
    })
}

/// A name written to look like this computer, but which is not one of its addresses: `localhost.example.com`,
/// `127.0.0.1.example`, `127.1`, `2130706433`, `0x7f000001` and the like. URL parsers and DNS may read short
/// numeric forms as loopback, so they are refused instead of guessed at.
fn looks_like_here(name: &str) -> bool {
    name.contains("localhost")
        || name.starts_with("127.")
        || name == "127"
        || name.starts_with("0x7f")
        || name.starts_with("0177.")
        || name.starts_with("::1")
        || name.starts_with("::ffff:127.")
        || name.bytes().all(|byte| byte.is_ascii_digit())
        || name.replace('.', "").bytes().all(|byte| byte.is_ascii_digit())
}

/// Whether a literal host is a loopback address. `None` for a look-alike or an ambiguous name. Only `localhost`,
/// 127.0.0.0/8, `::1` and IPv4-mapped loopback count as this computer.
fn loopback_literal(host: &str) -> Option<bool> {
    if host.is_empty() || !host.is_ascii() {
        return None;
    }
    let bracketed = host.starts_with('[');
    let name = host.trim_start_matches('[').trim_end_matches(']').to_ascii_lowercase();
    if let Ok(ip) = name.parse::<IpAddr>() {
        return Some(ip.to_canonical().is_loopback());
    }
    if name == "localhost" {
        return Some(true);
    }
    (shaped(&name, bracketed) && !looks_like_here(&name)).then_some(false)
}

/// The authority's host as written: `tauri::Url` normalises short numeric forms such as `127.1`, so its `host_str`
/// alone cannot decide where a key or a picture goes.
fn literal_host(authority: &str) -> Option<String> {
    if authority.contains(['@', '%']) {
        return None;
    }
    if let Some(inside) = authority.strip_prefix('[') {
        let (address, port) = inside.split_once(']')?;
        if !port.is_empty() && port.strip_prefix(':').is_none_or(|number| number.is_empty() || !number.bytes().all(|b| b.is_ascii_digit())) {
            return None;
        }
        return Some(format!("[{address}]"));
    }
    let (host, port) = authority.split_once(':').unwrap_or((authority, ""));
    if !port.is_empty() && !port.bytes().all(|byte| byte.is_ascii_digit()) {
        return None;
    }
    (!host.is_empty()).then(|| host.to_string())
}

fn acceptable(address: &str) -> bool {
    if !address.is_ascii()
        || address.contains(['?', '#', '\\'])
        || address.chars().any(|c| c.is_whitespace() || c.is_control())
    {
        return false;
    }
    let Some((_, rest)) = address.split_once("://") else { return false };
    let authority = rest.split('/').next().unwrap_or("");
    let Some(host) = literal_host(authority) else { return false };
    let Some(here) = loopback_literal(&host) else { return false };
    let Ok(url) = tauri::Url::parse(address) else { return false };
    match url.scheme() {
        "https" => true,
        "http" => here,
        _ => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const OK: &[&str] = &[
        "https://your-server/v1", "https://your-server:8443/v1", "https://192.168.1.5:8000/v1",
        "http://localhost:20128/v1", "http://127.0.0.1:18094/v1", "http://127.0.0.2:8000/v1",
        "http://[::1]:8000/v1", "http://[::ffff:127.0.0.1]:8000/v1", "https://localhost:8000/v1",
    ];
    const REFUSED: &[&str] = &[
        "http://your-server/v1", "http://10.0.0.5/v1", "ftp://127.0.0.1/v1", "your-server/v1", "https://",
        "https://localhost.example.com/v1", "https://127.0.0.1.example.com/v1", "http://localhost./v1",
        "http://127.0.0.1./v1", "http://127.1/v1", "http://2130706433/v1", "http://0x7f000001/v1",
        "http://127.000.000.1/v1", "http://[::ffff:127.999.999.999]/v1",
        "https://user:secret@your-server/v1", "https://user@your-server/v1", "https://:secret@your-server/v1",
        "https://your-server/v1?key=1", "https://your-server/v1#key", "https://your-server:port/v1",
        "https://your-server:65536/v1", "https://your%2dserver/v1", "https://your-server\\@elsewhere/v1",
        "https://loc\u{430}lhost/v1", "https://your-server/v1\nX", "https://[::1/v1",
        "ws://127.0.0.1:8000/v1",
    ];

    #[test]
    fn a_remote_server_needs_https_and_a_server_here_may_use_http() {
        for address in OK {
            assert_eq!(checked(address, "OPENSKYDIVE_API_BASE"), Ok(()), "{address}");
        }
    }

    #[test]
    fn look_alikes_credentials_queries_and_bad_ports_are_refused_with_a_named_sentence() {
        for address in REFUSED {
            let notice = checked(address, "OPENSKYDIVE_API_BASE").unwrap_err();
            assert_eq!(notice.code(), Some("failed.badAddress"), "{address}");
            assert!(notice.english().contains("OPENSKYDIVE_API_BASE"), "{address}");
            assert!(!notice.english().contains("secret"), "{address}");
        }
    }

    #[test]
    fn spaces_around_an_address_are_not_part_of_it() {
        assert_eq!(checked("  https://your-server/v1  ", "OPENSKYDIVE_API_BASE"), Ok(()));
    }
}
