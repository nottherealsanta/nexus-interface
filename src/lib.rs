//! Shared Nexus interface data, embedded so Rust clients do not reach into the
//! monorepo with relative include paths.
//!
//! A client replaces `include_str!("../../interface/manifest.toml")` with
//! [`MANIFEST`], `include_str!("../../interface/theme.toml")` with [`THEME`], and
//! a scenario include with the matching [`scenarios`] constant or
//! [`scenarios::get`]. The scenario module exposes named constants for common
//! cases and [`scenarios::ALL`] / [`scenarios::get`] for every JSON scenario.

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

    include!(concat!(env!("OUT_DIR"), "/scenarios.rs"));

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

/// The wake chime: a short beep the clients play the instant the wake word is
/// detected, before the spoken reply.
pub mod wake_fx;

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

    #[test]
    fn all_scenarios_are_exposed() {
        let scenario_count = std::fs::read_dir(concat!(env!("CARGO_MANIFEST_DIR"), "/scenarios"))
            .unwrap()
            .filter_map(Result::ok)
            .filter(|entry| {
                entry
                    .path()
                    .extension()
                    .is_some_and(|extension| extension == "json")
            })
            .count();
        assert_eq!(scenarios::ALL.len(), scenario_count);
        assert!(scenarios::get("mermaid").is_some());
    }
}
