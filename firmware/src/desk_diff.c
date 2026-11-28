#include "desk.h"

DepthMap desk_median(const DepthSamples *samples)
{
    DepthMap map = {0};
    for (unsigned zone = 0; zone < DESK_ZONES; ++zone) {
        uint16_t valid[SAMPLE_COUNT];
        unsigned count = 0;
        for (unsigned frame = 0; frame < SAMPLE_COUNT; ++frame) {
            uint16_t mm = samples->frames[frame].mm[zone];
            if (mm == 0)
                continue;
            unsigned i = count++;
            while (i > 0 && valid[i - 1] > mm) {
                valid[i] = valid[i - 1];
                --i;
            }
            valid[i] = mm;
        }
        if (count >= 3)
            map.mm[zone] = (uint16_t)(((uint32_t)valid[(count - 1) / 2] + valid[count / 2]) / 2);
    }
    return map;
}

DeskCheck desk_compare(const DepthMap *before, const DepthMap *after)
{
    uint64_t added = 0;
    uint64_t removed = 0;
    unsigned invalid = 0;
    for (unsigned zone = 0; zone < DESK_ZONES; ++zone) {
        if (before->mm[zone] == 0 || after->mm[zone] == 0) {
            ++invalid;
            continue;
        }
        int32_t delta = (int32_t)before->mm[zone] - after->mm[zone];
        if (delta > 12)
            added |= UINT64_C(1) << zone;
        else if (delta < -12)
            removed |= UINT64_C(1) << zone;
    }
    DeskStatus status = invalid ? DESK_SENSOR_UNCERTAIN : removed ? DESK_UNCERTAIN_CHANGE :
                        added ? DESK_POSSIBLE_ITEM : DESK_CLEAR;
    return (DeskCheck){ status, added | removed };
}
