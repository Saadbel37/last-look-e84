#ifndef PROTOCOL_H
#define PROTOCOL_H

#include <stddef.h>
#include "room.h"

#define COMMAND_CAPACITY 256
#define RESPONSE_CAPACITY 1024

typedef struct {
    char input[COMMAND_CAPACITY];
    size_t length;
    const char *error_reply;
} ProtocolReader;

typedef enum { PROTOCOL_MORE, PROTOCOL_REPLY, PROTOCOL_FAILURE } ProtocolReadResult;

ProtocolReadResult protocol_read(ProtocolReader *reader, Room *room, bool manual_clock,
                                 unsigned char byte, char output[RESPONSE_CAPACITY]);
int sim_console_run(void);

#endif
