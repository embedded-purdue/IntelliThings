//! MQTT 5 sensor publishing, room summaries, and demo readings.

extern crate alloc;

use crate::{readings, sntp};
use alloc::{
    format,
    string::{String, ToString},
};
use core::fmt::Write;
use embassy_net::{EthernetAddress, HardwareAddress, Ipv4Address, Stack, tcp::TcpSocket};
use embassy_time::{Duration, Timer, with_timeout};
use esp_println::println;
use rust_mqtt::{
    Bytes,
    buffer::AllocBuffer,
    client::{
        Client,
        event::Event,
        options::{ConnectOptions, PublicationOptions, TopicReference},
    },
    types::{MqttBinary, MqttString, TopicName},
};

const BROKER: Ipv4Address = Ipv4Address::new(192, 168, 1, 2);
const PORT: u16 = 1883;

/// Publishes the latest readings at QoS 1 every five seconds.
/// Reconnects after a failed connection or publish.
#[embassy_executor::task]
pub async fn publish_task(stack: Stack<'static>) {
    loop {
        stack.wait_config_up().await;
        // Wait for a real wall-clock timestamp.
        while sntp::unix_now().is_none() {
            Timer::after(Duration::from_secs(1)).await;
        }
        if let Err(error) = publish_session(stack).await {
            println!("MQTT publish failed: {}", error);
        }
        Timer::after(Duration::from_secs(5)).await;
    }
}

fn get_topic_path(mac: EthernetAddress) -> String {
    let [a, b, c, d, e, f] = mac.0;
    let mac_string = format!("{a:02X}:{b:02X}:{c:02X}:{d:02X}:{e:02X}:{f:02X}");
    format!("intellithings/{mac_string}/sensors")
}

/// Reads the synchronized clock and formats the current UTC timestamp.
fn get_timestamp() -> Result<heapless::String<32>, &'static str> {
    let unix = sntp::unix_now().ok_or("Clock has not synchronized")?;
    let time = companion_ui::clock::DateTime::from_unix(unix as i64, 0);
    let mut timestamp = heapless::String::<32>::new();
    write!(
        timestamp,
        "{:04}-{:02}-{:02}T{:02}:{:02}:{:02}Z",
        time.year, time.month, time.day, time.hour, time.minute, time.second
    )
    .map_err(|_| "Timestamp buffer too small")?;
    Ok(timestamp)
}

/// Share broker authentication between the publisher and subscribers.
fn connect_options() -> Result<ConnectOptions<'static>, &'static str> {
    let options = ConnectOptions::new().clean_start();
    match (option_env!("MQTT_USER"), option_env!("MQTT_PASSWORD")) {
        (Some(user), Some(password)) => Ok(options
            .user_name(MqttString::from_str(user).map_err(|_| "Invalid MQTT_USER")?)
            .password(MqttBinary::try_from(password).map_err(|_| "Invalid MQTT_PASSWORD")?)),
        (None, None) => Ok(options),
        _ => Err("Set both MQTT_USER and MQTT_PASSWORD in .cargo/esp-config.toml"),
    }
}

async fn publish_session(stack: Stack<'static>) -> Result<(), &'static str> {
    let HardwareAddress::Ethernet(mac) = stack.hardware_address();
    let topic_path = get_topic_path(mac);
    let node_id = mac.to_string();

    let options = connect_options()?;

    let mut rx = [0; 1024];
    let mut tx = [0; 1024];
    let mut socket = TcpSocket::new(stack, &mut rx, &mut tx);
    socket.set_timeout(Some(Duration::from_secs(10)));
    println!("MQTT: connecting to {}:{}", BROKER, PORT);
    with_timeout(Duration::from_secs(10), socket.connect((BROKER, PORT)))
        .await
        .map_err(|_| "TCP connection timed out")?
        .map_err(|error| {
            println!("MQTT: TCP connect error: {:?}", error);
            "TCP connection failed"
        })?;

    let mut buffer = AllocBuffer;
    let mut client = Client::<'_, '_, _, _, 1, 1, 1, 0, 1, 0, 0>::new(&mut buffer);
    // Let the broker assign a unique client ID.
    with_timeout(
        Duration::from_secs(10),
        client.connect(socket, &options, None),
    )
    .await
    .map_err(|_| "MQTT CONNECT timed out")?
    .map_err(|_| "MQTT CONNECT failed (check credentials and MQTT 5 broker support)")?;

    let topic = TopicName::new(MqttString::from_str(&topic_path).map_err(|_| "Topic name error")?)
        .ok_or("Topic name error")?;
    let options = PublicationOptions::new(TopicReference::Name(topic)).at_least_once();
    let mut payload = [0u8; 512];
    loop {
        let readings = readings::latest();
        let timestamp = get_timestamp()?;
        let len = readings
            .to_json(&node_id, &timestamp, &mut payload)
            .map_err(|_| "JSON serialization failed")?;
        with_timeout(Duration::from_secs(10), async {
            let packet_id = client
                .publish(&options, Bytes::from(&payload[..len]))
                .await
                .map_err(|_| "PUBLISH failed")?
                .ok_or("QoS 1 publish did not return a packet ID")?;

            loop {
                match client
                    .poll()
                    .await
                    .map_err(|_| "Failed waiting for PUBACK")?
                {
                    Event::PublishAcknowledged(ack) if ack.packet_identifier == packet_id => break,
                    Event::PublishRejected(_) => return Err("Broker rejected the publication"),
                    _ => {}
                }
            }
            Ok(())
        })
        .await
        .map_err(|_| "MQTT publish timed out")??;
        println!("MQTT: broker acknowledged message on {}", topic_path);
        Timer::after(Duration::from_secs(5)).await;
    }
}

const SUMMARY_TOPIC: &str = "intellithings/ai/rooms/living_room/summary";
const INFERENCE_STATUS_TOPIC: &str = "intellithings/ai/inference_status";

/// Receives inference status and shows the agent's thinking state on the screen and light bar.
#[embassy_executor::task]
pub async fn inference_status_task(stack: Stack<'static>) {
    loop {
        stack.wait_config_up().await;
        if let Err(error) =
            subscribe_session(stack, INFERENCE_STATUS_TOPIC, handle_inference_status).await
        {
            println!("Inference status MQTT failed: {}", error);
        }
        Timer::after(Duration::from_secs(5)).await;
    }
}

/// Receives AI summaries independently of local or demo sensor readings.
#[embassy_executor::task]
pub async fn summary_task(stack: Stack<'static>) {
    // Loop only for when connection or subscription fails
    // subsribe_session will only be exited when this is some failure
    loop {
        stack.wait_config_up().await;
        if let Err(error) = subscribe_session(stack, SUMMARY_TOPIC, handle_summary).await {
            println!("Summary MQTT failed: {}", error);
        }
        Timer::after(Duration::from_secs(5)).await;
    }
}

#[cfg(feature = "demo")]
const DEMO_TOPIC: &str = "intellithings/demo/living_room";

/// Listens for readings over mqtt
#[cfg(feature = "demo")]
#[embassy_executor::task]
pub async fn demo_task(stack: Stack<'static>) {
    // Loop only for when connection or subscription fails
    // subsribe_session will only be exited when this is some failure
    loop {
        stack.wait_config_up().await;
        if let Err(error) = subscribe_session(stack, DEMO_TOPIC, handle_demo_readings).await {
            println!("Demo MQTT failed: {}", error);
        }
        Timer::after(Duration::from_secs(5)).await;
    }
}

// Only returns on error
async fn subscribe_session(
    stack: Stack<'static>,
    topic_path: &str,
    handle_message: fn(&[u8]),
) -> Result<(), &'static str> {
    use core::num::NonZero;
    use embassy_time::Instant;
    use rust_mqtt::{client::options::SubscriptionOptions, config::KeepAlive, types::TopicFilter};

    let options = connect_options()?
        .keep_alive(KeepAlive::Seconds(NonZero::new(30).unwrap()))
        .maximum_packet_size(NonZero::new(2048).unwrap());
    let mut rx = [0; 1024];
    let mut tx = [0; 1024];
    let mut socket = TcpSocket::new(stack, &mut rx, &mut tx);
    socket.set_timeout(Some(Duration::from_secs(60)));
    with_timeout(Duration::from_secs(10), socket.connect((BROKER, PORT)))
        .await
        .map_err(|_| "TCP connection timed out")?
        .map_err(|_| "TCP connection failed")?;

    let mut buffer = AllocBuffer;
    let mut client = Client::<'_, '_, _, _, 1, 1, 1, 0, 1, 0, 0>::new(&mut buffer);
    with_timeout(
        Duration::from_secs(10),
        client.connect(socket, &options, None),
    )
    .await
    .map_err(|_| "MQTT CONNECT timed out")?
    .map_err(|_| "MQTT CONNECT failed")?;

    let topic = TopicFilter::new(MqttString::from_str(topic_path).unwrap()).unwrap();
    let subscription = SubscriptionOptions::new().at_least_once();
    with_timeout(Duration::from_secs(10), async {
        let packet_id = client
            .subscribe(topic, &subscription)
            .await
            .map_err(|_| "SUBSCRIBE failed")?;
        loop {
            match client.poll().await.map_err(|_| "SUBACK receive failed")? {
                Event::Suback(ack) if ack.packet_identifier == packet_id => {
                    return if ack.reason_code.is_success() {
                        Ok(())
                    } else {
                        Err("Broker rejected subscription")
                    };
                }
                // Retained publications can arrive before SUBACK.
                Event::Publish(message) => handle_message(message.message.as_bytes()),
                _ => {}
            }
        }
    })
    .await
    .map_err(|_| "SUBSCRIBE timed out")??;
    println!("MQTT: listening on {}", topic_path);

    let mut next_ping = Instant::now() + Duration::from_secs(15);
    let mut ping_pending = false;
    loop {
        if Instant::now() >= next_ping {
            if ping_pending {
                return Err("MQTT ping response timed out");
            }
            with_timeout(Duration::from_secs(10), client.ping())
                .await
                .map_err(|_| "MQTT ping timed out")?
                .map_err(|_| "MQTT ping failed")?;
            ping_pending = true;
            next_ping = Instant::now() + Duration::from_secs(15);
        }
        // Only poll_header is cancel-safe. Once a header arrives, finish its body
        // or drop this connection before retrying.
        match with_timeout(
            next_ping.saturating_duration_since(Instant::now()),
            client.poll_header(),
        )
        .await
        {
            Ok(header) => {
                let header = header.map_err(|_| "MQTT header receive failed")?;
                match with_timeout(Duration::from_secs(10), client.poll_body(header))
                    .await
                    .map_err(|_| "MQTT body receive timed out")?
                    .map_err(|_| "MQTT body receive failed")?
                {
                    Event::Publish(message) => handle_message(message.message.as_bytes()),
                    Event::Pingresp => ping_pending = false,
                    _ => {}
                }
            }
            Err(_) => continue,
        }
    }
}

fn handle_inference_status(payload: &[u8]) {
    #[derive(serde::Deserialize)]
    enum State {
        #[serde(rename = "start thinking")]
        StartThinking,
        #[serde(rename = "stop thinking")]
        StopThinking,
    }

    #[derive(serde::Deserialize)]
    struct InferenceStatus {
        state: State,
    }

    let mut scratch = [0; 2048];
    match serde_json_core::from_slice_escaped::<InferenceStatus>(payload, &mut scratch) {
        Ok((
            InferenceStatus {
                state: State::StartThinking,
            },
            _,
        )) => crate::display::set_thinking(true),
        Ok((
            InferenceStatus {
                state: State::StopThinking,
            },
            _,
        )) => crate::display::set_thinking(false),
        Err(error) => println!(
            "Inference status MQTT: ignoring invalid status JSON: {:?}",
            error
        ),
    }
}

fn handle_summary(payload: &[u8]) {
    #[derive(serde::Deserialize)]
    struct Summary {
        #[serde(deserialize_with = "readings::deserialize_text")]
        text: Option<heapless::String<{ companion_ui::model::MAX_TEXT }>>,
    }

    // The unescape buffer must fit the received string before it is truncated.
    let mut scratch = [0; 2048];
    match serde_json_core::from_slice_escaped::<Summary>(payload, &mut scratch) {
        Ok((Summary { text: Some(text) }, _)) => crate::display::set_summary(&text),
        Ok(_) => println!("Summary MQTT: ignoring summary without text"),
        Err(error) => println!("Summary MQTT: ignoring invalid summary JSON: {:?}", error),
    }
}

#[cfg(feature = "demo")]
fn handle_demo_readings(payload: &[u8]) {
    println!(
        "Demo MQTT: received {} bytes on {}",
        payload.len(),
        DEMO_TOPIC
    );
    match core::str::from_utf8(payload) {
        Ok(json) => println!("Demo MQTT: payload: {:?}", json),
        Err(error) => println!("Demo MQTT: invalid UTF-8 payload: {:?}", error),
    }
    match readings::Readings::from_json(payload) {
        Ok(snapshot) => {
            println!("Demo MQTT: parsed readings: {:?}", snapshot);
            if let Some(text) = &snapshot.text {
                crate::display::set_summary(text);
            }
            readings::publish(&snapshot);
            crate::display::update();
        }
        Err(error) => println!("Demo MQTT: ignoring invalid summary JSON: {:?}", error),
    }
}
