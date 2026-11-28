#include "protocol.h"

#include <stdio.h>

int sim_console_run(void)
{
    Room room = {0};
    ProtocolReader reader = {0};
    char output[RESPONSE_CAPACITY];

    for (int c; (c = getchar()) != EOF;) {
        ProtocolReadResult result = protocol_read(&reader, &room, true, (unsigned char)c, output);
        if (result == PROTOCOL_MORE)
            continue;
        if (result == PROTOCOL_FAILURE) {
            fputs("Simulator response exceeded its buffer\n", stderr);
            return 1;
        }
        if (puts(output) < 0 || fflush(stdout) != 0)
            return 1;
    }

    if (reader.length || reader.error_reply) {
        fputs("Incomplete NDJSON request\n", stderr);
        return 1;
    }
    return ferror(stdin) ? 1 : 0;
}
