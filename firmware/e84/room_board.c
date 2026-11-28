#include "room_board.h"
#include "protocol.h"
#include "sensor_hal.h"

typedef struct {
    uint32_t since_ms;
    bool sampled;
    bool stable;
} Button;

static Room room;
static Button advance_button, find_button;
static ProtocolReader uart;
static char reply[RESPONSE_CAPACITY];
static uint32_t last_second;

static bool button_pressed(Button *button, bool level, uint32_t now)
{
    if (level != button->sampled) {
        button->sampled = level;
        button->since_ms = now;
    }
    if (button->sampled == button->stable || (uint32_t)(now - button->since_ms) < 30u)
        return false;
    button->stable = button->sampled;
    return button->stable;
}

static void advance_demo(void)
{
    DepthSamples samples;

    switch (room.state) {
    case ROOM_FREE:
        room_book(&room, 120, true);
        break;
    case ROOM_RESERVED_WAITING:
        sim_depth_samples(SCENE_UNCHANGED, &samples);
        room_check_in(&room, CHECKIN_CAPSENSE, &samples);
        break;
    case ROOM_ACTIVE:
        sim_depth_samples(SCENE_UNCHANGED, &samples);
        room_end(&room, &samples, AI_NOT_RUN);
        break;
    }
}

static void demo_find_or_acknowledge(void)
{
    if (room.state == ROOM_ACTIVE) {
        DepthSamples samples;
        sim_depth_samples(SCENE_CHARGER, &samples);
        room_end(&room, &samples, AI_FLOOR_ITEM);
    } else {
        room_dismiss(&room);
    }
}

static void sync_booking_clock(RoomState previous, uint32_t now)
{
    if (previous == ROOM_FREE && room.state == ROOM_RESERVED_WAITING)
        last_second = now;
}

void room_board_step(uint32_t now, bool advance, bool find)
{
    room.hw.uptime_sec = now / 1000u;
    uint32_t elapsed = (uint32_t)(now - last_second) / 1000u;
    if (elapsed) {
        room_tick(&room, elapsed);
        last_second += elapsed * 1000u;
    }

    RoomState previous = room.state;
    if (button_pressed(&advance_button, advance, now))
        advance_demo();
    if (button_pressed(&find_button, find, now))
        demo_find_or_acknowledge();
    sync_booking_clock(previous, now);
}

const Room *room_board_state(void)
{
    return &room;
}

RoomHardware *room_board_hardware(void)
{
    return &room.hw;
}

void room_board_seed_entropy(uint32_t entropy)
{
    room_seed_entropy(&room, entropy);
}

unsigned room_board_leds(void)
{
    if (room.state == ROOM_ACTIVE)
        return ROOM_LED_RED;
    if (room.state == ROOM_RESERVED_WAITING)
        return ROOM_LED_BLUE;
    bool alert = room.desk.status == DESK_POSSIBLE_ITEM ||
                 room.desk.status == DESK_UNCERTAIN_CHANGE ||
                 room.desk.status == DESK_SENSOR_UNCERTAIN;
    return alert ? ROOM_LED_RED | ROOM_LED_GREEN : ROOM_LED_GREEN;
}

const char *room_board_command(uint32_t now, const char *json_line)
{
    if (!json_line)
        return NULL;
    ProtocolReader local = {0};
    RoomState previous = room.state;
    ProtocolReadResult result = PROTOCOL_MORE;
    for (const unsigned char *p = (const unsigned char *)json_line; *p; ++p) {
        result = protocol_read(&local, &room, false, *p, reply);
        if (result != PROTOCOL_MORE)
            break;
    }
    if (result == PROTOCOL_MORE)
        result = protocol_read(&local, &room, false, '\n', reply);
    sync_booking_clock(previous, now);
    if (result == PROTOCOL_FAILURE)
        return "{\"ok\":false,\"error\":\"RESPONSE_TOO_LONG\"}";
    return result == PROTOCOL_REPLY ? reply : NULL;
}

const char *room_board_receive(uint32_t now, unsigned char byte)
{
    RoomState previous = room.state;
    ProtocolReadResult result = protocol_read(&uart, &room, false, byte, reply);
    sync_booking_clock(previous, now);
    if (result == PROTOCOL_FAILURE)
        return "{\"ok\":false,\"error\":\"RESPONSE_TOO_LONG\"}";
    return result == PROTOCOL_REPLY ? reply : NULL;
}
