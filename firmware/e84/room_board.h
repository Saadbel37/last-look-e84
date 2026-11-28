#ifndef ROOM_BOARD_H
#define ROOM_BOARD_H

#include <stdbool.h>
#include <stdint.h>
#include "room.h"

enum { ROOM_LED_RED = 1, ROOM_LED_GREEN = 2, ROOM_LED_BLUE = 4 };

void room_board_step(uint32_t now_ms, bool advance, bool find);
unsigned room_board_leds(void);
const char *room_board_receive(uint32_t now_ms, unsigned char byte);
const char *room_board_command(uint32_t now_ms, const char *json_line);
const Room *room_board_state(void);
RoomHardware *room_board_hardware(void);
void room_board_seed_entropy(uint32_t entropy);

#endif
