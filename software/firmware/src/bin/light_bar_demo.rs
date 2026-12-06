//! Light bar demo: cycles through every light bar state in the design (the light bar sheet's
//! four rows, then the screen states with their own bar), without Wi-Fi, sensors or the
//! display, to check the strip, each animation and switching between them.
//!
//! Flash with `cargo run --release --bin light_bar_demo`; the log names each pattern as it starts.
//! Wiring is the same as the main firmware: GPIO10 -> level shifter -> strip DIN, shared GND.

#![no_std]
#![no_main]

// Only the current-draw estimate needs the engine directly; callers just use `light_bar`.
use companion_ui::lightbar;
use embassy_executor::Spawner;
use embassy_time::{Duration, Timer};
use esp_hal::{clock::CpuClock, timer::timg::TimerGroup};
use esp_println::println;
use intelli_things::{
    led::{self, Led},
    light_bar::{self, Pattern, Rgb},
};

esp_bootloader_esp_idf::esp_app_desc!();

#[panic_handler]
fn panic(info: &core::panic::PanicInfo) -> ! {
    println!("Light bar demo panic: {}", info);
    loop {
        core::hint::spin_loop();
    }
}

extern crate alloc;

/// A state to show: its name in the design, the pattern, and for how many seconds.
type Step = (&'static str, Pattern, u64);

/// Light bar sheet, row 1: air quality.
const AIR_QUALITY: [Step; 7] = [
    ("Air Color: good", Pattern::Calm(light_bar::GOOD), 5),
    ("Air Color: moderate", Pattern::Calm(light_bar::WARN), 4),
    ("Air Color: bad", Pattern::Calm(light_bar::BAD), 4),
    // the director's meter is CO2 ppm / 2000
    ("Level Meter: CO2 ~700 ppm", Pattern::Meter(0.35), 4),
    ("Level Meter: CO2 ~1300 ppm", Pattern::Meter(0.66), 4),
    (
        "Point Room: 2nd of 4 rooms, moderate",
        Pattern::PointRoom { colour: light_bar::WARN, slot: 1, slots: 4 },
        5,
    ),
    (
        "Room Segments: good / moderate / good, the moderate room pulsing",
        Pattern::Rooms {
            colours: [light_bar::GOOD, light_bar::WARN, light_bar::GOOD, light_bar::GOOD],
            count: 3,
            pulse: 0b010,
        },
        6,
    ),
];

/// Light bar sheet, row 2: the agent.
const AGENT: [Step; 6] = [
    ("Unread: breathing", Pattern::Unread, 6),
    ("Thinking: comet", Pattern::Thinking, 6),
    ("Confirm: warm sweep, then fade", Pattern::Confirm, 6),
    ("Fan Speed: off", Pattern::FanSpeed(0.0), 3),
    ("Fan Speed: 40%", Pattern::FanSpeed(0.4), 5),
    ("Fan Speed: 100%", Pattern::FanSpeed(1.0), 5),
];

/// Light bar sheet, row 3: presence and time. Sunrise and wind-down are sped up to 12 s.
const PRESENCE_TIME: [Step; 4] = [
    ("Greeting: flare from the centre", Pattern::Greeting, 5),
    ("Night Light: dim centre", Pattern::Night, 5),
    ("Sunrise: 12 s instead of ~30 min", Pattern::Sunrise { secs: 12 }, 14),
    ("Wind-down: 12 s instead of ~30 min", Pattern::WindDown { secs: 12 }, 14),
];

/// Light bar sheet, row 4: utility.
const UTILITY: [Step; 4] = [
    ("Countdown: 10 s timer, then 3 flashes", Pattern::Countdown { secs: 10 }, 14),
    (
        "Mirror Lights: warm lamp at 70%",
        Pattern::Mirror { colour: light_bar::WARM, level: 0.7 },
        5,
    ),
    ("Status Pixel: hub offline", Pattern::Offline, 5),
    (
        "Compare: this room good vs. kitchen moderate",
        Pattern::Compare { left: light_bar::GOOD, right: light_bar::WARN, split: 0.5 },
        5,
    ),
];

/// Screen states with their own light bar: Air Alert, Boot, Setup and Test.
const SCREENS: [Step; 4] = [
    ("Air Alert: red pulse", Pattern::Alert, 5),
    ("Boot: 3 of 5 steps done", Pattern::Boot { done: 3, total: 5 }, 5),
    ("Setup: Wi-Fi setup chase", Pattern::Setup, 5),
    ("Test: red / green / blue / white bars", Pattern::Test, 5),
];

#[esp_rtos::main]
async fn main(spawner: Spawner) -> ! {
    let peripherals = esp_hal::init(esp_hal::Config::default().with_cpu_clock(CpuClock::max()));
    esp_alloc::heap_allocator!(size: 8 * 1024);
    let timg0 = TimerGroup::new(peripherals.TIMG0);
    esp_rtos::start(timg0.timer0, peripherals.FROM_CPU_INTR0);

    let led = Led::new(peripherals.RMT, peripherals.GPIO10).expect("LED strip start");
    spawner.spawn(light_bar::task(led).expect("light bar task"));
    println!(
        "Light bar demo: {} pixels, brightness cap {}",
        led::NUM_LEDS,
        light_bar::BRIGHTNESS_CAP
    );

    loop {
        // Underneath, like the display's pattern: a smooth sweep through the meter's
        // green -> amber -> red bands, like CO2 rising
        println!("== Level Meter sweep: 0% -> 100%");
        for step in 0..=50 {
            light_bar::set_pattern(Pattern::Meter(step as f32 / 50.0), 0.0);
            Timer::after(Duration::from_millis(80)).await;
        }
        light_bar::set_pattern(Pattern::Off, 0.0);

        // On top, like MQTT states later: each one through light_bar::show()
        show_all("Air quality", &AIR_QUALITY).await;
        show_all("The agent", &AGENT).await;
        show_all("Presence & time", &PRESENCE_TIME).await;
        show_all("Utility", &UTILITY).await;
        show_all("Screen states", &SCREENS).await;

        // An override with a duration hands the bar back by itself
        println!("== Override for 3 s, then back to the display's pattern (off)");
        light_bar::show(Pattern::Unread, Some(Duration::from_secs(3)));
        Timer::after(Duration::from_secs(5)).await;
    }
}

/// Shows each state from the start of its animation for its number of seconds, then hands
/// the bar back.
async fn show_all(group: &str, steps: &[Step]) {
    println!("== {}", group);
    for &(name, pattern, secs) in steps {
        println!("{} (~{} mA)", name, peak_ma(&pattern, secs));
        light_bar::show(pattern, None);
        Timer::after(Duration::from_secs(secs)).await;
    }
    light_bar::clear();
}

/// Rough peak strip current for a pattern over its run, from the engine's estimate.
fn peak_ma(pattern: &Pattern, secs: u64) -> u32 {
    let mut frame = [Rgb::default(); led::NUM_LEDS];
    (0..secs * 4)
        .map(|q| {
            lightbar::render(pattern, q as f32 / 4.0, light_bar::BRIGHTNESS_CAP, &mut frame);
            lightbar::estimate_ma(&frame)
        })
        .max()
        .unwrap_or(0)
}
