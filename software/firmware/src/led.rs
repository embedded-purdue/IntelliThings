//! WS2812B strip driver for the ESP32-C6.
//!
//! [`NUM_LEDS`] is the one place the strip length is set; the light bar and the demo follow it.
//! The pulse frame lives in a `static` here, not on the heap, so the strip never takes
//! memory from Wi-Fi's heap.
//!
//! Frames go out with a blocking send while interrupts are off, the same way as
//! `led_strip_test`. The RMT's hardware buffer holds only 96 pulses, so the driver has
//! to keep refilling it during a frame, with about 60 µs to spare each time. esp-hal's
//! async send only refills when the executor gets back to the task, which often comes
//! too late once other tasks are running, so the strip got a broken frame and stayed dark.
//! The cost: interrupts are off for each frame (about 30 µs per pixel plus 0.8 ms of latch).

use embassy_time::Instant;
pub use companion_ui::lightbar::Rgb;
use esp_hal::{
    Blocking,
    gpio::{Level, interconnect::PeripheralOutput},
    peripherals::RMT,
    rmt::{Channel, ConfigError, Error, PulseCode, Rmt, Tx, TxChannelConfig, TxChannelCreator},
    time::Rate,
};
use static_cell::ConstStaticCell;

const BITS_PER_PIXEL: usize = 24;
// At 80 MHz with a divider of 2, each tick is 25 ns.
const ZERO: PulseCode = PulseCode::new(Level::High, 16, Level::Low, 34);
const ONE: PulseCode = PulseCode::new(Level::High, 32, Level::Low, 18);
const RESET: PulseCode = PulseCode::new(Level::Low, 16_000, Level::Low, 16_000);

/// Addressable pixels on the strip (can differ from the LED count). Set this to the strip
/// you wire up; a shorter value leaves the extra LEDs dark.
///
/// Each pixel costs 96 bytes of static RAM and ~30 µs per frame with interrupts off.
pub const NUM_LEDS: usize = 26;

/// Pulses for one frame: 24 per pixel, plus reset and end marker.
const FRAME_LEN: usize = NUM_LEDS * BITS_PER_PIXEL + 2;

/// The strip's pulse frame, in its own static memory rather than the shared heap:
/// when it came from the heap, Wi-Fi scans silently dropped access points.
static FRAME: ConstStaticCell<[PulseCode; FRAME_LEN]> = ConstStaticCell::new([ZERO; FRAME_LEN]);

/// The 24 pulses for one pixel. WS2812B takes green first, most significant bit first.
fn encode(color: Rgb) -> [PulseCode; BITS_PER_PIXEL] {
    let mut pixel = [ZERO; BITS_PER_PIXEL];
    for (component, value) in pixel.chunks_exact_mut(8).zip([color.g, color.r, color.b]) {
        for (bit, pulse) in component.iter_mut().enumerate() {
            if value & (0x80 >> bit) != 0 {
                *pulse = ONE;
            }
        }
    }
    pixel
}

/// A WS2812B strip of [`NUM_LEDS`] pixels on one RMT channel.
pub struct Led<'d> {
    /// `None` after a send that never finished; the strip stays off from then on.
    channel: Option<Channel<'d, Blocking, Tx>>,
    frame: &'static mut [PulseCode; FRAME_LEN],
}

impl<'d> Led<'d> {
    /// Initializes RMT channel 0 on the strip's data pin.
    ///
    /// Call it once: it takes the static pulse frame, and a second call panics.
    pub fn new(rmt: RMT<'d>, pin: impl PeripheralOutput<'d>) -> Result<Self, ConfigError> {
        let frame = FRAME.take();
        let rmt = Rmt::new(rmt, Rate::from_mhz(80))?;
        let config = TxChannelConfig::default()
            .with_clk_divider(2)
            // Both TX memory blocks: twice the refill headroom
            .with_memsize(2)
            .with_idle_output(true)
            .with_idle_output_level(Level::Low);
        let channel = rmt.channel0.configure_tx(&config)?.with_pin(pin);

        let pixel_data_len = frame.len() - 2;
        frame[..pixel_data_len].fill(ZERO);
        frame[pixel_data_len] = RESET;
        frame[pixel_data_len + 1] = PulseCode::end_marker();
        Ok(Self {
            channel: Some(channel),
            frame,
        })
    }

    /// Sets every pixel to the given RGB values (0–255).
    pub async fn set_color(&mut self, red: u8, green: u8, blue: u8) -> Result<(), Error> {
        let pixel = encode(Rgb::new(red, green, blue));
        let pixel_data_len = self.frame.len() - 2;
        for pulses in self.frame[..pixel_data_len].chunks_exact_mut(BITS_PER_PIXEL) {
            pulses.copy_from_slice(&pixel);
        }
        self.send()
    }

    /// Sends one color per pixel, first pixel nearest DIN.
    ///
    /// Pixels past the end of `pixels` are turned off; extra entries in `pixels` are ignored.
    pub async fn show(&mut self, pixels: &[Rgb]) -> Result<(), Error> {
        let pixel_data_len = self.frame.len() - 2;
        for (i, pulses) in self.frame[..pixel_data_len]
            .chunks_exact_mut(BITS_PER_PIXEL)
            .enumerate()
        {
            pulses.copy_from_slice(&encode(pixels.get(i).copied().unwrap_or_default()));
        }
        self.send()
    }

    /// Turns off every pixel.
    pub async fn off(&mut self) -> Result<(), Error> {
        self.set_color(0, 0, 0).await
    }

    /// Sends the frame with interrupts off so every refill is on time.
    fn send(&mut self) -> Result<(), Error> {
        let Some(channel) = self.channel.take() else {
            return Err(Error::TransmissionError);
        };
        // A frame takes 30 µs a pixel plus the latch; give up well after that
        // rather than hang with interrupts off.
        let limit_us = (NUM_LEDS as u64 * 30 + 800) * 2 + 1_000;
        let frame = &self.frame[..];
        let (result, channel) = critical_section::with(|_| {
            let mut tx = match channel.transmit(frame) {
                Ok(tx) => tx,
                Err((err, channel)) => return (Err(err), Some(channel)),
            };
            let start = Instant::now();
            // poll() also does the buffer refills
            while !tx.poll() {
                if start.elapsed().as_micros() > limit_us {
                    return (Err(Error::TransmissionError), None);
                }
            }
            match tx.wait() {
                Ok(channel) => (Ok(()), Some(channel)),
                Err((err, channel)) => (Err(err), Some(channel)),
            }
        });
        self.channel = channel;
        result
    }
}
