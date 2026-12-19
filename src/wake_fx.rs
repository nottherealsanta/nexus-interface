//! The wake chime shared by the clients: a short rising two-note beep played the
//! instant the wake word is detected, before the spoken reply. Generated, not a
//! file, so both clients play the identical sound at any output rate.

/// Total length of the chime in seconds.
pub const CHIME_SECONDS: f32 = 0.18;

const NOTES: [(f32, f32, f32); 2] = [
    // (frequency Hz, start s, length s)
    (880.0, 0.0, 0.08),
    (1318.5, 0.08, 0.10),
];
const PEAK: f32 = 0.28;
const EDGE_SECONDS: f32 = 0.006;

/// Mono f32 samples in -1.0..=1.0 for the chime at `sample_rate`.
pub fn chime(sample_rate: u32) -> Vec<f32> {
    let rate = sample_rate.max(1) as f32;
    let len = (CHIME_SECONDS * rate).round() as usize;
    let mut out = vec![0.0_f32; len];
    for (freq, start, length) in NOTES {
        let first = (start * rate) as usize;
        let count = (length * rate) as usize;
        for i in 0..count {
            let Some(slot) = out.get_mut(first + i) else { break };
            let t = i as f32 / rate;
            let attack = (t / EDGE_SECONDS).min(1.0);
            let release = ((length - t) / (length * 0.6)).clamp(0.0, 1.0);
            let envelope = attack * release * release;
            *slot += PEAK * envelope * (std::f32::consts::TAU * freq * t).sin();
        }
    }
    out
}

/// The chime as little-endian mono PCM16 at `sample_rate`.
pub fn chime_pcm16(sample_rate: u32) -> Vec<i16> {
    chime(sample_rate)
        .into_iter()
        .map(|s| (s.clamp(-1.0, 1.0) * i16::MAX as f32) as i16)
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn chime_is_short_bounded_and_audible() {
        for rate in [16_000, 24_000, 48_000] {
            let samples = chime(rate);
            assert_eq!(samples.len(), (CHIME_SECONDS * rate as f32).round() as usize);
            let peak = samples.iter().fold(0.0_f32, |m, s| m.max(s.abs()));
            assert!(peak > 0.1 && peak <= 1.0, "peak {peak}");
            assert!(samples.first().unwrap().abs() < 0.01);
            assert!(samples.last().unwrap().abs() < 0.01);
        }
        assert_eq!(chime_pcm16(24_000).len(), chime(24_000).len());
    }
}
