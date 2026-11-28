#ifndef ROOM_H
#define ROOM_H

#include <stdbool.h>
#include <stdint.h>
#include "desk.h"

typedef enum { ROOM_FREE, ROOM_RESERVED_WAITING, ROOM_ACTIVE } RoomState;
typedef enum { RELEASE_NONE, RELEASE_NO_SHOW, RELEASE_EARLY_FINISH, RELEASE_END_OF_SLOT } ReleaseReason;
typedef enum { ROOM_PRIVACY_STRICT, ROOM_EMPTY_ROOM_AI } RoomMode;
typedef enum { ITEM_NOWHERE, ITEM_DESK, ITEM_FLOOR } ItemLocation;
typedef enum { AI_NOT_RUN, AI_CLEAR, AI_FLOOR_ITEM } AiResult;
typedef enum { CHECKIN_NONE, CHECKIN_CAPSENSE, CHECKIN_QR_TOKEN, CHECKIN_BLE_PROXIMITY } CheckinMethod;

typedef struct {
    bool on_board;
    bool trng_ok;
    bool imu_ok;
    bool capsense_ok;
    bool tof_ok;
    bool watchdog_ok;
    uint32_t imu_mg;
    uint32_t imu_bumps;
    uint32_t uptime_sec;
} RoomHardware;

typedef struct {
    RoomState state;
    RoomMode mode;
    ReleaseReason last_release;
    CheckinMethod checkin_method;
    uint32_t duration_min;
    uint32_t booking_remaining_sec;
    uint32_t grace_total_sec;
    uint32_t grace_remaining_sec;
    uint32_t checkin_token;
    uint32_t token_elapsed_sec;
    uint32_t token_seed;
    RoomHardware hw;
    DepthMap baseline;
    DeskCheck desk;
    ItemLocation item_location;
    uint32_t slot;
    uint32_t previous_slot;
    uint32_t ticket_id;
    uint32_t ticket_slot;
    bool ticket_open;
} Room;

void room_seed_entropy(Room *room, uint32_t entropy);
bool room_book(Room *room, uint32_t duration_min, bool demo_scale);
bool room_check_in(Room *room, CheckinMethod method, const DepthSamples *samples);
bool room_check_in_token(Room *room, uint32_t token, const DepthSamples *samples);
bool room_end(Room *room, const DepthSamples *samples, AiResult ai);
bool room_recheck(Room *room, const DepthSamples *samples, AiResult ai);
bool room_dismiss(Room *room);
bool room_can_report(const Room *room);
bool room_report_found(Room *room);
bool room_close_ticket(Room *room, uint32_t ticket_id);
void room_tick(Room *room, uint32_t seconds);

#endif
