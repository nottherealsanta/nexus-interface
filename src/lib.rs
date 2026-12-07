//! Shared Nexus interface data, embedded so Rust clients do not reach into the
//! monorepo with relative include paths.
//!
//! A client replaces `include_str!("../../interface/manifest.toml")` with
//! [`MANIFEST`], `include_str!("../../interface/theme.toml")` with [`THEME`], and
//! a scenario include with the matching [`scenarios`] constant or
//! [`scenarios::get`].

/// The command, settings and navigation manifest (`manifest.toml`).
pub const MANIFEST: &str = include_str!("../manifest.toml");

/// The colour, glyph and role theme (`theme.toml`).
pub const THEME: &str = include_str!("../theme.toml");

/// Shared UI scenarios used by client unit tests.
pub mod scenarios {
    /// A live assistant response split into partial checkpoints.
    pub const LIVE_PARTIAL: &str = include_str!("../scenarios/live-partial.json");
    /// A Manager barge-in while a turn is running.
    pub const MANAGER_BARGE_IN: &str = include_str!("../scenarios/manager-barge-in.json");
    /// A Manager turn that goes silent.
    pub const MANAGER_LIVE_SILENCE: &str = include_str!("../scenarios/manager-live-silence.json");
    /// Provider token usage and context meters.
    pub const PROVIDER_USAGE: &str = include_str!("../scenarios/provider-usage.json");
    /// Recorder view state shared by the TUI and Rune.
    pub const RECORDER_VIEW: &str = include_str!("../scenarios/recorder-view.json");
    /// Terminal evidence rendering after a command finishes.
    pub const TERMINAL_EVIDENCE: &str = include_str!("../scenarios/terminal-evidence.json");

    /// Every exposed scenario, keyed by its file stem (without `.json`).
    pub const ALL: &[(&str, &str)] = &[
        ("live-partial", LIVE_PARTIAL),
        ("manager-barge-in", MANAGER_BARGE_IN),
        ("manager-live-silence", MANAGER_LIVE_SILENCE),
        ("provider-usage", PROVIDER_USAGE),
        ("recorder-view", RECORDER_VIEW),
        ("terminal-evidence", TERMINAL_EVIDENCE),
    ];

    /// Look up a scenario by file stem or file name (`"live-partial"` or
    /// `"live-partial.json"`).
    pub fn get(name: &str) -> Option<&'static str> {
        let name = name.strip_suffix(".json").unwrap_or(name);
        ALL.iter()
            .find(|(stem, _)| *stem == name)
            .map(|(_, source)| *source)
    }
}

/// Presentation-only dictate effects shared by the clients: the microphone's
/// dot ribbon. The draft itself is never changed and times are seconds on the
/// caller's clock.
pub mod dictation_fx;

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn shared_data_is_present() {
        assert!(MANIFEST.contains("[[command]]"));
        assert!(THEME.contains("[meta]"));
        assert_eq!(
            scenarios::get("live-partial"),
            Some(scenarios::LIVE_PARTIAL)
        );
        assert_eq!(
            scenarios::get("live-partial.json"),
            Some(scenarios::LIVE_PARTIAL)
        );
        assert_eq!(scenarios::get("missing"), None);
    }
}
