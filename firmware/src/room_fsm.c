#include "room.h"

#define CHECKIN_TOKEN_ROTATE_SEC 30u

/* Mix hardware TRNG entropy into the rotating 6-digit QR token generator. */
void room_seed_entropy(Room *room, uint32_t entropy)
{
    uint32_t mixed = room->token_seed ^ entropy ^ 0x9E3779B9u;
    room->token_seed = mixed ? mixed : 0x5A17E84Du;
}

/* Uses hardware-seeded entropy on E84 (MXCRYPTO TRNG) or deterministic LCG on desktop. */
static uint32_t next_checkin_token(Room *room)
{
    uint32_t prev = room->checkin_token;
    uint32_t state = room->token_seed;
    if (state == 0u)
        state = 0x5A17E84Du ^ (room->slot * 2654435761u) ^ (room->duration_min * 40503u);
    uint32_t token;
    do {
        state = state * 1664525u + 1013904223u;
        token = 100000u + (state % 900000u);
    } while (token == prev);
    room->token_seed = state;
    return token;
}

bool room_book(Room *room, uint32_t duration_min, bool demo_scale)
{
    if (room->state != ROOM_FREE || duration_min == 0 || duration_min > 1440)
        return false;

    uint32_t scale = demo_scale ? 1 : 60;
    uint32_t booking_sec = duration_min * scale;
    uint32_t grace_sec = (booking_sec * 5 + 99) / 100;
    if (grace_sec == 0)
        grace_sec = 1;
    if (grace_sec > booking_sec)
        grace_sec = booking_sec;
    room->duration_min = duration_min;
    room->booking_remaining_sec = booking_sec;
    room->grace_total_sec = grace_sec;
    room->grace_remaining_sec = grace_sec;
    room->last_release = RELEASE_NONE;
    room->checkin_method = CHECKIN_NONE;
    ++room->slot;
    room->token_elapsed_sec = 0;
    room->checkin_token = next_checkin_token(room);
    room->state = ROOM_RESERVED_WAITING;
    return true;
}

bool room_check_in(Room *room, CheckinMethod method, const DepthSamples *samples)
{
    if (room->state != ROOM_RESERVED_WAITING || method == CHECKIN_NONE)
        return false;
    room->state = ROOM_ACTIVE;
    room->grace_remaining_sec = 0;
    room->checkin_token = 0;
    room->token_elapsed_sec = 0;
    room->checkin_method = method;
    if (room->mode == ROOM_PRIVACY_STRICT)
        room->baseline = desk_median(samples);
    room->desk = (DeskCheck){0};
    room->item_location = ITEM_NOWHERE;
    return true;
}

bool room_check_in_token(Room *room, uint32_t token, const DepthSamples *samples)
{
    if (room->state != ROOM_RESERVED_WAITING || room->checkin_token == 0 ||
        token != room->checkin_token)
        return false;
    return room_check_in(room, CHECKIN_QR_TOKEN, samples);
}

static void check_for_items(Room *room, const DepthSamples *samples, AiResult ai)
{
    room->desk = (DeskCheck){0};
    room->item_location = ITEM_NOWHERE;
    if (room->mode == ROOM_PRIVACY_STRICT) {
        DepthMap after = desk_median(samples);
        room->desk = desk_compare(&room->baseline, &after);
        if (room->desk.status == DESK_POSSIBLE_ITEM)
            room->item_location = ITEM_DESK;
    } else {
        switch (ai) {
        case AI_NOT_RUN:
            room->desk.status = DESK_SENSOR_UNCERTAIN;
            break;
        case AI_CLEAR:
            room->desk.status = DESK_CLEAR;
            break;
        case AI_FLOOR_ITEM:
            room->desk.status = DESK_POSSIBLE_ITEM;
            room->item_location = ITEM_FLOOR;
            break;
        }
    }
}

bool room_end(Room *room, const DepthSamples *samples, AiResult ai)
{
    if (room->state != ROOM_ACTIVE)
        return false;
    check_for_items(room, samples, ai);
    room->last_release = room->booking_remaining_sec ? RELEASE_EARLY_FINISH : RELEASE_END_OF_SLOT;
    room->previous_slot = room->slot;
    room->booking_remaining_sec = 0;
    room->state = ROOM_FREE;
    return true;
}

bool room_recheck(Room *room, const DepthSamples *samples, AiResult ai)
{
    if (room->state == ROOM_ACTIVE || room->desk.status != DESK_POSSIBLE_ITEM)
        return false;
    check_for_items(room, samples, ai);
    return true;
}

bool room_dismiss(Room *room)
{
    if (room->desk.status != DESK_POSSIBLE_ITEM &&
        room->desk.status != DESK_UNCERTAIN_CHANGE &&
        room->desk.status != DESK_SENSOR_UNCERTAIN)
        return false;
    room->desk = (DeskCheck){DESK_ACKNOWLEDGED, 0};
    room->item_location = ITEM_NOWHERE;
    return true;
}

bool room_can_report(const Room *room)
{
    return room->mode == ROOM_PRIVACY_STRICT && room->state == ROOM_ACTIVE &&
           room->previous_slot != 0 && !room->ticket_open;
}

bool room_report_found(Room *room)
{
    if (!room_can_report(room))
        return false;
    ++room->ticket_id;
    room->ticket_slot = room->previous_slot;
    room->ticket_open = true;
    return true;
}

bool room_close_ticket(Room *room, uint32_t ticket_id)
{
    if (!room->ticket_open || room->ticket_id != ticket_id)
        return false;
    room->ticket_open = false;
    return true;
}

void room_tick(Room *room, uint32_t seconds)
{
    if (room->state == ROOM_RESERVED_WAITING) {
        if (seconds >= room->grace_remaining_sec) {
            room->state = ROOM_FREE;
            room->last_release = RELEASE_NO_SHOW;
            room->grace_remaining_sec = 0;
            room->booking_remaining_sec = 0;
            room->checkin_token = 0;
            room->token_elapsed_sec = 0;
        } else {
            room->grace_remaining_sec -= seconds;
            room->booking_remaining_sec -= seconds;
            room->token_elapsed_sec += seconds;
            if (room->token_elapsed_sec >= CHECKIN_TOKEN_ROTATE_SEC) {
                uint32_t steps = room->token_elapsed_sec / CHECKIN_TOKEN_ROTATE_SEC;
                room->token_elapsed_sec %= CHECKIN_TOKEN_ROTATE_SEC;
                if (steps > 8u)
                    steps = 8u;
                while (steps--)
                    room->checkin_token = next_checkin_token(room);
            }
        }
    } else if (room->state == ROOM_ACTIVE) {
        room->booking_remaining_sec = seconds >= room->booking_remaining_sec
            ? 0 : room->booking_remaining_sec - seconds;
    }
}
