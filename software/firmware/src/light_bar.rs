//! Light bar: animates the WS2812B strip with `companion-ui`'s pattern engine.
//!
//! The display hands over its pattern every frame ([`set_pattern`]). Other code can put one
//! pattern on top with [`show`] until it ends or is cleared ([`clear`], [`clear_if`]):
//!
//! ```ignore
//! light_bar::show(Pattern::FanSpeed(0.4), None);
//! light_bar::clear_if(&Pattern::FanSpeed(0.0)); // clears only a fan pattern
//! ```
//! States, rules and where each one's data should come from: `LIGHT_BAR.md`.

use core::cell::Cell;
use core::mem::discriminant;

use companion_ui::lightbar;
pub use companion_ui::lightbar::{
    ACCENT, BAD, BLUE, FAN, GOOD, GREY, NIGHT, POOR, Pattern, Rgb, WARM, WARN, WHITE,
};
use embassy_sync::blocking_mutex::{Mutex, raw::CriticalSectionRawMutex};
use embassy_time::{Duration, Instant, Timer};
use esp_println::println;

use crate::led::{self, Led};
use crate::readings::Readings;

/// Brightness ceiling, 0–1. Every pattern is scaled by this, which also limits the strip's
/// current draw. The companion node uses 0.35 for its 24 LEDs.
pub const BRIGHTNESS_CAP: f32 = 0.35;

/// About 30 frames a second.
const FRAME_MS: u64 = 33;

/// The display's pattern and when (ms since boot) it started; its animation time counts from there.
static CURRENT: Mutex<CriticalSectionRawMutex, Cell<(Pattern, u64)>> =
    Mutex::new(Cell::new((Pattern::Off, 0)));

/// Switches the display's pattern to `pattern`, `elapsed_s` seconds into its animation.
/// Called by the display task; other code uses [`show`].
///
/// Call it as often as you like: passing the same pattern and elapsed time each frame
/// keeps the animation running smoothly.
pub fn set_pattern(pattern: Pattern, elapsed_s: f32) {
    let now = Instant::now().as_millis();
    let start = now.saturating_sub((elapsed_s.max(0.0) * 1000.0) as u64);
    CURRENT.lock(|c| c.set((pattern, start)));
}

/// A pattern shown on top of the display's choice.
#[derive(Clone, Copy)]
struct Override {
    pattern: Pattern,
    /// When it started (ms since boot); its animation time counts from here.
    start: u64,
    /// When it ends (ms since boot); `None` = until it finishes playing or is cleared.
    until: Option<u64>,
}

static OVERRIDE: Mutex<CriticalSectionRawMutex, Cell<Option<Override>>> =
    Mutex::new(Cell::new(None));

/// Shows `pattern` on top of the display's choice, for `duration` or (when `None`) until it
/// finishes playing or is cleared. Replaces whatever [`show`] put up before.
///
/// Showing the identical pattern again changes nothing; changing a setting of the same
/// kind of pattern keeps its animation going, except for timed patterns, which restart.
/// See `LIGHT_BAR.md`.
pub fn show(pattern: Pattern, duration: Option<Duration>) {
    let now = Instant::now().as_millis();
    let until = duration.map(|d| now + d.as_millis());
    OVERRIDE.lock(|c| {
        let start = match c.get() {
            // a repeat, e.g. a retained message delivered again: leave it exactly as it is
            Some(o) if o.pattern == pattern => return,
            // a new setting for the same kind: keep the animation's clock
            Some(o) if same_kind(&o.pattern, &pattern) && !lightbar::is_timed(&pattern) => o.start,
            _ => now,
        };
        c.set(Some(Override { pattern, start, until }));
    });
}

/// Hands the bar back to the display's pattern.
pub fn clear() {
    OVERRIDE.lock(|c| c.set(None));
}

/// Hands the bar back only if the pattern on top is the same kind as `kind` (its settings
/// don't matter), so stopping your state never removes someone else's.
/// E.g. `clear_if(&Pattern::FanSpeed(0.0))` clears any fan speed.
pub fn clear_if(kind: &Pattern) {
    OVERRIDE.lock(|c| {
        if c.get().is_some_and(|o| same_kind(&o.pattern, kind)) {
            c.set(None);
        }
    });
}

/// Fan level shown for `fan_on` (0–1); [`Readings`] only says on/off, not the speed.
const FAN_LEVEL: f32 = 0.6;
/// Brightness shown for `light_on` (0–1); [`Readings`] has no level or colour.
const LIGHT_LEVEL: f32 = 0.6;

/// Puts the room's devices from a snapshot on the bar: a running fan as Fan Speed, a light
/// that's on as Mirror Lights (warm). One override shows at a time, so the fan wins when
/// both are on. While neither is on, the bar shows the display's pattern (air quality, ...).
///
/// `display::update()` calls this with every new snapshot, so the device states only need
/// to land in [`Readings`]. Unknown (`None`) counts as off, since each snapshot replaces the
/// whole previous one. Turning a device off only clears its own pattern.
pub fn show_devices(readings: &Readings) {
    let fan = readings.fan_on.unwrap_or(false);
    let light = readings.light_on.unwrap_or(false);
    let mirror = |level| Pattern::Mirror { colour: WARM, level };

    if fan {
        // A repeat of the same fan level changes nothing
        show(Pattern::FanSpeed(FAN_LEVEL), None);
    } else if light {
        show(mirror(LIGHT_LEVEL), None);
    }
    if !fan {
        clear_if(&Pattern::FanSpeed(0.0));
    }
    if !light {
        clear_if(&mirror(0.0));
    }
}

fn same_kind(a: &Pattern, b: &Pattern) -> bool {
    discriminant(a) == discriminant(b)
}

/// Display states that are too important to hide under an override.
fn always_shows(p: &Pattern) -> bool {
    matches!(p, Pattern::Alert | Pattern::Boot { .. } | Pattern::Setup)
}

/// The pattern on the bar now and when it started. An override that has run out or finished
/// playing is removed here.
fn active(now: u64) -> (Pattern, u64) {
    let display = CURRENT.lock(|c| c.get());
    let shown = OVERRIDE.lock(|c| {
        let o = c.get()?;
        let played_s = now.saturating_sub(o.start) as f32 / 1000.0;
        let ended = o.until.is_some_and(|until| now >= until)
            || lightbar::plays_for(&o.pattern).is_some_and(|end| played_s >= end);
        if ended {
            c.set(None);
            return None;
        }
        Some(o)
    });
    match shown {
        Some(o) if !always_shows(&display.0) => (o.pattern, o.start),
        _ => display,
    }
}

/// The pattern on the bar now.
pub fn current() -> Pattern {
    active(Instant::now().as_millis()).0
}

/// Renders the current pattern onto the strip forever.
#[embassy_executor::task]
pub async fn task(mut led: Led<'static>) {
    let mut frame = [Rgb::default(); led::NUM_LEDS];
    let mut reported = false;
    loop {
        let now = Instant::now().as_millis();
        let (pattern, start) = active(now);
        let t = now.saturating_sub(start) as f32 / 1000.0;
        lightbar::render(&pattern, t, BRIGHTNESS_CAP, &mut frame);
        match led.show(&frame).await {
            Ok(()) => reported = false,
            // Report a failure once, not 30 times a second
            Err(err) if !reported => {
                println!("Light bar: RMT error {:?}", err);
                reported = true;
            }
            Err(_) => {}
        }
        Timer::after(Duration::from_millis(FRAME_MS)).await;
    }
}
