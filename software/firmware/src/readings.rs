//! Sensor snapshots shared by the main loop, display, and MQTT publisher.

use core::cell::RefCell;
use embassy_sync::blocking_mutex::{Mutex, raw::CriticalSectionRawMutex};

static LATEST: Mutex<CriticalSectionRawMutex, RefCell<Readings>> =
    Mutex::new(RefCell::new(Readings {
        temperature_c: None,
        humidity_percent: None,
        voc_index: None,
        co2_ppm: None,
        lux: None,
        distance_mm: None,
        pm1_0: None,
        pm2_5: None,
        pm10: None,
        presence: None,
        fan_on: None,
        light_on: None,
        text: None,
    }));

/// Replaces the shared snapshot after a complete sensor pass.
pub fn publish(readings: &Readings) {
    LATEST.lock(|latest| *latest.borrow_mut() = readings.clone());
}

/// Copies the snapshot so callers can use it without holding the lock.
/// Valid for both demo and normal mode
pub fn latest() -> Readings {
    LATEST.lock(|latest| latest.borrow().clone())
}

#[derive(Debug, Default, Clone, serde::Serialize, serde::Deserialize)]
pub struct Readings {
    pub temperature_c: Option<f32>,

    #[serde(rename = "humidity_pct")]
    pub humidity_percent: Option<f32>,

    pub voc_index: Option<i32>,
    pub co2_ppm: Option<u16>,
    pub lux: Option<f32>,
    pub distance_mm: Option<u16>,

    #[serde(rename = "pm1_0_ugm3")]
    pub pm1_0: Option<u16>,

    #[serde(rename = "pm2_5_ugm3")]
    pub pm2_5: Option<u16>,

    #[serde(rename = "pm10_ugm3")]
    pub pm10: Option<u16>,

    pub presence: Option<bool>,

    /// Whether the room's fan is running. Not measured by this node: it comes from MQTT
    /// (the demo snapshot today). Left out of the published JSON when unknown.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub fan_on: Option<bool>,

    /// Whether the room's light is on. Same source and rules as `fan_on`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub light_on: Option<bool>,

    /// Latest AI summary for the display; omitted when no summary is present.
    #[serde(
        default,
        deserialize_with = "deserialize_text",
        serialize_with = "serialize_text",
        skip_serializing_if = "Option::is_none"
    )]
    pub text: Option<heapless::String<{ companion_ui::model::MAX_TEXT }>>,
}

impl Readings {
    /// Decodes a snapshot using the same field names as `to_json`.
    /// Missing values become `None`; metadata such as `node_id` and `ts` is ignored.
    pub fn from_json(payload: &[u8]) -> Result<Self, serde_json_core::de::Error> {
        let mut scratch = [0; companion_ui::model::MAX_TEXT];
        serde_json_core::from_slice_escaped(payload, &mut scratch).map(|(readings, _)| readings)
    }

    /// Writes a complete JSON payload and returns its length in bytes.
    /// Only send `buffer[..len]` after serialization succeeds.
    pub fn to_json(
        &self,
        node_id: &str,
        ts: &str,
        buffer: &mut [u8],
    ) -> Result<usize, serde_json_core::ser::Error> {
        #[derive(serde::Serialize)]
        struct Payload<'a> {
            node_id: &'a str,
            #[serde(flatten)]
            readings: &'a Readings,
            ts: &'a str,
        }

        serde_json_core::to_slice(
            &Payload {
                node_id,
                readings: self,
                ts,
            },
            buffer,
        )
    }
}

pub(crate) fn deserialize_text<'de, D>(
    deserializer: D,
) -> Result<Option<heapless::String<{ companion_ui::model::MAX_TEXT }>>, D::Error>
where
    D: serde::Deserializer<'de>,
{
    struct Text(heapless::String<{ companion_ui::model::MAX_TEXT }>);

    impl<'de> serde::Deserialize<'de> for Text {
        fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
            struct TextVisitor;

            impl<'de> serde::de::Visitor<'de> for TextVisitor {
                type Value = Text;

                fn expecting(&self, formatter: &mut core::fmt::Formatter) -> core::fmt::Result {
                    formatter.write_str("summary text")
                }

                fn visit_str<E: serde::de::Error>(self, text: &str) -> Result<Text, E> {
                    Ok(Text(companion_ui::model::truncated(text)))
                }
            }

            deserializer.deserialize_str(TextVisitor)
        }
    }

    let text = <Option<Text> as serde::Deserialize>::deserialize(deserializer)?;
    Ok(text.map(|text| text.0))
}

fn serialize_text<S>(
    text: &Option<heapless::String<{ companion_ui::model::MAX_TEXT }>>,
    serializer: S,
) -> Result<S::Ok, S::Error>
where
    S: serde::Serializer,
{
    serde::Serialize::serialize(&text.as_deref(), serializer)
}
