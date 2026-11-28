#include "protocol.h"
#include "sensor_hal.h"

#include <ctype.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

typedef enum { JSON_STRING, JSON_UINT, JSON_BOOL } JsonType;

typedef struct {
    char name[24];
    JsonType type;
    char text[32];
    uint32_t number;
} Field;

typedef struct {
    Field fields[3];
    size_t count;
} Object;

static void whitespace(const char **p)
{
    while (**p == ' ' || **p == '\t' || **p == '\r' || **p == '\n')
        ++*p;
}

static bool consume(const char **p, char expected)
{
    whitespace(p);
    if (**p != expected)
        return false;
    ++*p;
    return true;
}

static bool string(const char **p, char *value, size_t capacity)
{
    if (!consume(p, '"'))
        return false;
    size_t n = 0;
    while (**p != '"') {
        unsigned char c = (unsigned char)**p;
        if (c < 32 || c >= 127 || c == '\\' || n == capacity - 1)
            return false;
        value[n++] = (char)c;
        ++*p;
    }
    ++*p;
    value[n] = '\0';
    return true;
}

static const Field *field(const Object *object, const char *name)
{
    for (size_t i = 0; i < object->count; ++i)
        if (strcmp(object->fields[i].name, name) == 0)
            return &object->fields[i];
    return NULL;
}

static bool parse(const char *p, Object *object)
{
    if (!consume(&p, '{'))
        return false;
    do {
        if (object->count == sizeof object->fields / sizeof object->fields[0])
            return false;
        Field *f = &object->fields[object->count];
        if (!string(&p, f->name, sizeof f->name) ||
            field(object, f->name) || !consume(&p, ':'))
            return false;
        whitespace(&p);
        if (*p == '"') {
            f->type = JSON_STRING;
            if (!string(&p, f->text, sizeof f->text))
                return false;
        } else if (strncmp(p, "true", 4) == 0 || strncmp(p, "false", 5) == 0) {
            f->type = JSON_BOOL;
            f->number = *p == 't';
            p += f->number ? 4 : 5;
        } else {
            f->type = JSON_UINT;
            if (!isdigit((unsigned char)*p) ||
                (*p == '0' && isdigit((unsigned char)p[1])))
                return false;
            while (isdigit((unsigned char)*p)) {
                uint32_t digit = (uint32_t)(*p++ - '0');
                if (f->number > (UINT32_MAX - digit) / 10)
                    return false;
                f->number = f->number * 10 + digit;
            }
        }
        ++object->count;
    } while (consume(&p, ','));
    if (!consume(&p, '}'))
        return false;
    whitespace(&p);
    return *p == '\0';
}

static const char *sim_checkout(Room *room, const char *event)
{
    DeskScene scene = SCENE_UNCHANGED;
    AiResult ai = AI_NOT_RUN;
    bool recheck = event && strcmp(event, "ITEM_PICKED_UP") == 0;
    if (event) {
        if (recheck || strcmp(event, "EARLY_LEAVE") == 0) {
            ai = AI_CLEAR;
        } else if (strcmp(event, "FLOOR_BACKPACK") == 0) {
            if (room->mode != ROOM_EMPTY_ROOM_AI)
                return "CAMERA_MODULE_NOT_PRESENT";
            ai = AI_FLOOR_ITEM;
        } else {
            if (strcmp(event, "LEAVE_WITH_ITEM") == 0)
                scene = SCENE_CHARGER;
            else if (strcmp(event, "NUDGED_LAPTOP") == 0)
                scene = SCENE_MOVED_LAPTOP;
            else if (strcmp(event, "SENSOR_DROPOUT") == 0)
                scene = SCENE_DROPOUT;
            else
                return "UNKNOWN_EVENT";
            if (room->mode != ROOM_PRIVACY_STRICT)
                return "DEPTH_MODE_REQUIRED";
        }
    }
    DepthSamples samples;
    if (room->mode == ROOM_PRIVACY_STRICT)
        sim_depth_samples(scene, &samples);
    if (recheck)
        return room_recheck(room, &samples, ai) ? NULL : "NO_ALERT";
    return room_end(room, &samples, ai) ? NULL : "NO_ACTIVE_BOOKING";
}

static bool parse_token_6(const char *text, uint32_t *token)
{
    uint32_t value = 0;
    for (size_t i = 0; i < 6; ++i) {
        if (!isdigit((unsigned char)text[i]))
            return false;
        value = value * 10u + (uint32_t)(text[i] - '0');
    }
    if (text[6] != '\0' || value < 100000u)
        return false;
    *token = value;
    return true;
}

static const char *apply_checkin(Room *room, const Object *object)
{
    const Field *method = field(object, "method");
    const Field *token = field(object, "token");
    size_t expected = 1u + (method != NULL) + (token != NULL);
    if (object->count != expected ||
        (method && method->type != JSON_STRING) ||
        (token && token->type != JSON_STRING))
        return "INVALID_CHECKIN";

    CheckinMethod chosen = token ? CHECKIN_QR_TOKEN : CHECKIN_CAPSENSE;
    if (method) {
        if (strcmp(method->text, "CAPSENSE") == 0)
            chosen = CHECKIN_CAPSENSE;
        else if (strcmp(method->text, "QR_TOKEN") == 0)
            chosen = CHECKIN_QR_TOKEN;
        else if (strcmp(method->text, "BLE_PROXIMITY") == 0)
            chosen = CHECKIN_BLE_PROXIMITY;
        else
            return "INVALID_CHECKIN_METHOD";
    }
    if (chosen != CHECKIN_QR_TOKEN && token)
        return "INVALID_CHECKIN";
    if (room->state != ROOM_RESERVED_WAITING)
        return "NO_WAITING_BOOKING";

    DepthSamples baseline;
    if (room->mode == ROOM_PRIVACY_STRICT)
        sim_depth_samples(SCENE_UNCHANGED, &baseline);
    if (chosen == CHECKIN_QR_TOKEN) {
        uint32_t code = 0;
        if (!token || !parse_token_6(token->text, &code))
            return "INVALID_CHECKIN_TOKEN";
        return room_check_in_token(room, code, &baseline) ? NULL : "INVALID_CHECKIN_TOKEN";
    }
    return room_check_in(room, chosen, &baseline) ? NULL : "NO_WAITING_BOOKING";
}

static const char *apply(Room *room, const Object *object, bool manual_clock)
{
    const Field *cmd = field(object, "cmd");
    if (!cmd || cmd->type != JSON_STRING)
        return "EXPECTED_COMMAND";
    if (strcmp(cmd->text, "STATUS") == 0 && object->count == 1)
        return NULL;
    if (strcmp(cmd->text, "CHECKIN") == 0)
        return apply_checkin(room, object);
    if (strcmp(cmd->text, "CAPSENSE_DISMISS") == 0 && object->count == 1)
        return room_dismiss(room) ? NULL : "NO_ALERT";
    if (strcmp(cmd->text, "END") == 0 && object->count == 1)
        return sim_checkout(room, NULL);
    if (strcmp(cmd->text, "SIM_EVENT") == 0) {
        const Field *event = field(object, "type");
        if (!event || event->type != JSON_STRING || object->count != 2)
            return "INVALID_EVENT";
        return sim_checkout(room, event->text);
    }
    if (strcmp(cmd->text, "HW_PLUG_CAMERA") == 0) {
        const Field *connected = field(object, "connected");
        if (!connected || connected->type != JSON_BOOL || object->count != 2)
            return "INVALID_MODULE";
        if (room->state != ROOM_FREE)
            return "ROOM_NOT_FREE";
        if (room->ticket_open)
            return "TICKET_ALREADY_OPEN";
        RoomHardware saved_hw = room->hw;
        uint32_t saved_seed = room->token_seed;
        *room = (Room){
            .mode = connected->number ? ROOM_EMPTY_ROOM_AI : ROOM_PRIVACY_STRICT,
            .token_seed = saved_seed,
            .hw = saved_hw,
        };
        return NULL;
    }
    if (strcmp(cmd->text, "PEER_DECLARE_LOST") == 0) {
        const Field *location = field(object, "location");
        if (object->count != 2 || !location || location->type != JSON_STRING ||
            strcmp(location->text, "FLOOR_UNDER_TABLE") != 0)
            return "INVALID_LOCATION";
        if (room->mode != ROOM_PRIVACY_STRICT)
            return "DEPTH_MODE_REQUIRED";
        if (room->state != ROOM_ACTIVE)
            return "NO_ACTIVE_BOOKING";
        if (room->previous_slot == 0)
            return "NO_PREVIOUS_GROUP";
        return room_report_found(room) ? NULL : "TICKET_ALREADY_OPEN";
    }
    if (strcmp(cmd->text, "PEER_TICKET_CLAIMED") == 0) {
        const Field *ticket = field(object, "ticket_id");
        if (object->count != 2 || !ticket || ticket->type != JSON_UINT)
            return "INVALID_TICKET";
        return room_close_ticket(room, ticket->number) ? NULL : "TICKET_NOT_FOUND";
    }
    if (strcmp(cmd->text, "BOOK") == 0) {
        const Field *duration = field(object, "duration_min");
        const Field *demo = field(object, "demo_scale");
        if (!duration || duration->type != JSON_UINT || (demo && demo->type != JSON_BOOL) ||
            object->count != (demo ? 3u : 2u) ||
            duration->number == 0 || duration->number > 1440)
            return "INVALID_BOOKING";
        return room_book(room, duration->number, demo && demo->number) ? NULL : "ROOM_NOT_FREE";
    }
    if (strcmp(cmd->text, "TICK") == 0) {
        if (!manual_clock)
            return "BOARD_CLOCK_IN_USE";
        const Field *seconds = field(object, "seconds");
        if (!seconds || seconds->type != JSON_UINT || object->count != 2)
            return "INVALID_TICK";
        room_tick(room, seconds->number);
        return NULL;
    }
    return "UNKNOWN_COMMAND";
}

static void write_zones(uint64_t mask, char zones[DESK_ZONES * 6 + 2])
{
    char *p = zones;
    *p++ = '[';
    for (unsigned zone = 0; zone < DESK_ZONES; ++zone) {
        if (!(mask & (UINT64_C(1) << zone)))
            continue;
        if (p != zones + 1)
            *p++ = ',';
        *p++ = '[';
        *p++ = (char)('0' + zone / DESK_SIDE);
        *p++ = ',';
        *p++ = (char)('0' + zone % DESK_SIDE);
        *p++ = ']';
    }
    *p++ = ']';
    *p = '\0';
}

static bool exchange(Room *room, bool manual_clock, const char *input,
                     char *output, size_t capacity)
{
    Object object = {0};
    const char *error = parse(input, &object) ? apply(room, &object, manual_clock) : "INVALID_JSON";
    int length;
    if (error) {
        length = snprintf(output, capacity, "{\"ok\":false,\"error\":\"%s\"}", error);
    } else {
        const char *states[] = {"FREE", "RESERVED_WAITING", "ACTIVE"};
        const char *reasons[] = {"NONE", "NO_SHOW", "EARLY_FINISH", "END_OF_SLOT"};
        const char *methods[] = {"NONE", "CAPSENSE", "QR_TOKEN", "BLE_PROXIMITY"};
        const char *checks[] = {"NONE", "CLEAR", "POSSIBLE_ITEM", "UNCERTAIN_CHANGE",
                                "SENSOR_UNCERTAIN", "ACKNOWLEDGED"};
        const char *locations[] = {"NONE", "DESK", "FLOOR"};
        bool camera = room->mode == ROOM_EMPTY_ROOM_AI;
        char zones[DESK_ZONES * 6 + 2];
        write_zones(room->desk.changed, zones);
        char token_json[16] = "null";
        if (room->state == ROOM_RESERVED_WAITING && room->checkin_token)
            snprintf(token_json, sizeof token_json, "\"%06" PRIu32 "\"", room->checkin_token);
        char ticket[96] = "null";
        if (room->ticket_open)
            snprintf(ticket, sizeof ticket,
                "{\"ticket_id\":%" PRIu32 ",\"previous_slot\":%" PRIu32
                ",\"location\":\"FLOOR_UNDER_TABLE\"}", room->ticket_id, room->ticket_slot);
        length = snprintf(output, capacity,
            "{\"ok\":true,\"room\":\"2B\",\"state\":\"%s\",\"booking_duration_min\":%" PRIu32
            ",\"booking_remaining_sec\":%" PRIu32 ",\"grace_total_sec\":%" PRIu32
            ",\"grace_remaining_sec\":%" PRIu32 ",\"checkin_token\":%s,\"checkin_method\":\"%s\""
            ",\"last_release\":\"%s\",\"diff_status\":\"%s\",\"changed_zones\":%s"
            ",\"item_location\":\"%s\",\"simulation\":true,\"hw_mode\":\"%s\""
            ",\"camera_hw_detected\":%s,\"can_report_found\":%s,\"peer_lost_ticket\":%s"
            ",\"privacy\":{\"mic\":\"OFF\",\"cam_active\":false,\"media_bytes_sent\":0}"
            ",\"hardware\":{\"on_board\":%s,\"trng\":%s,\"imu\":%s,\"capsense\":%s"
            ",\"tof\":%s,\"watchdog\":%s,\"imu_mg\":%" PRIu32 ",\"imu_bumps\":%" PRIu32
            ",\"uptime_sec\":%" PRIu32 "}}",
            states[room->state], room->duration_min,
            room->booking_remaining_sec, room->grace_total_sec, room->grace_remaining_sec,
            token_json, methods[room->checkin_method],
            reasons[room->last_release], checks[room->desk.status], zones,
            locations[room->item_location], camera ? "EMPTY_ROOM_AI" : "PRIVACY_STRICT",
            camera ? "true" : "false", room_can_report(room) ? "true" : "false", ticket,
            room->hw.on_board ? "true" : "false",
            room->hw.trng_ok ? "true" : "false",
            room->hw.imu_ok ? "true" : "false",
            room->hw.capsense_ok ? "true" : "false",
            room->hw.tof_ok ? "true" : "false",
            room->hw.watchdog_ok ? "true" : "false",
            room->hw.imu_mg, room->hw.imu_bumps, room->hw.uptime_sec);
    }
    return length >= 0 && (size_t)length < capacity;
}

ProtocolReadResult protocol_read(ProtocolReader *reader, Room *room, bool manual_clock,
                                 unsigned char byte, char output[RESPONSE_CAPACITY])
{
    if (byte != '\n') {
        if (reader->error_reply)
            return PROTOCOL_MORE;
        if (byte == '\0')
            reader->error_reply = "{\"ok\":false,\"error\":\"INVALID_JSON\"}";
        else if (reader->length == sizeof reader->input - 2)
            reader->error_reply = "{\"ok\":false,\"error\":\"COMMAND_TOO_LONG\"}";
        else
            reader->input[reader->length++] = (char)byte;
        return PROTOCOL_MORE;
    }

    reader->input[reader->length] = '\0';
    bool ok;
    if (reader->error_reply) {
        strcpy(output, reader->error_reply);
        ok = true;
    } else {
        ok = exchange(room, manual_clock, reader->input, output, RESPONSE_CAPACITY);
    }
    reader->length = 0;
    reader->error_reply = NULL;
    return ok ? PROTOCOL_REPLY : PROTOCOL_FAILURE;
}
