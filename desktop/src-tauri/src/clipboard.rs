//! A web address on the clipboard, to fill in the Add a feed sheet as the Mac's sheet does
//! from `NSPasteboard`. The page's own `navigator.clipboard` would make WebView2 ask for
//! permission, and its prompt takes focus while the person is typing. Reading here needs no
//! prompt, and only an http or https address reaches the page: any other text that
//! happens to be on the clipboard stays out of it.

/// The clipboard's text when it is one http or https address, or nothing.
#[tauri::command]
pub fn clipboard_address() -> Option<String> {
    // A headless run reads FYKE_CLIPBOARD alone, so checks never see the real clipboard.
    let text = match std::env::var("FYKE_CLIPBOARD") {
        Ok(text) => text,
        Err(_) if crate::testmode::headless() => return None,
        Err(_) => arboard::Clipboard::new().ok()?.get_text().ok()?,
    };
    address(&text)
}

/// Longer than any feed address a person copies, short enough to never carry a document.
const LONGEST: usize = 2048;

fn address(text: &str) -> Option<String> {
    let text = text.trim();
    if text.len() > LONGEST || text.chars().any(char::is_whitespace) {
        return None;
    }
    let url = url::Url::parse(text).ok()?;
    (matches!(url.scheme(), "http" | "https") && url.host().is_some()).then(|| text.to_string())
}

#[cfg(test)]
mod tests {
    use super::address;

    #[test]
    fn keeps_one_web_address() {
        assert_eq!(address("  https://example.com/feed.xml\n").as_deref(), Some("https://example.com/feed.xml"));
        assert_eq!(address("http://example.com").as_deref(), Some("http://example.com"));
    }

    #[test]
    fn refuses_everything_else() {
        for text in [
            "",
            "hello",
            "example.com",
            "file:///etc/passwd",
            "javascript:alert(1)",
            "https://a.com b",
            "https://a.com\nsecret",
            "https://",
        ] {
            assert_eq!(address(text), None, "{text:?}");
        }
        assert_eq!(address(&format!("https://example.com/{}", "a".repeat(2100))), None);
    }
}
