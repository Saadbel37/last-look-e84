#ifndef DESK_H
#define DESK_H

#include <stdint.h>

enum { DESK_SIDE = 8, DESK_ZONES = 64, SAMPLE_COUNT = 5 };

typedef enum {
    DESK_NONE, DESK_CLEAR, DESK_POSSIBLE_ITEM, DESK_UNCERTAIN_CHANGE,
    DESK_SENSOR_UNCERTAIN, DESK_ACKNOWLEDGED
} DeskStatus;

typedef struct { uint16_t mm[DESK_ZONES]; } DepthMap;
typedef struct { DepthMap frames[SAMPLE_COUNT]; } DepthSamples;
typedef struct { DeskStatus status; uint64_t changed; } DeskCheck;

DepthMap desk_median(const DepthSamples *samples);
DeskCheck desk_compare(const DepthMap *before, const DepthMap *after);

#endif
