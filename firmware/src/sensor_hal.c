#include "sensor_hal.h"

#include <stdbool.h>

void sim_depth_samples(DeskScene scene, DepthSamples *samples)
{
    for (unsigned f = 0; f < SAMPLE_COUNT; ++f) {
        for (unsigned zone = 0; zone < DESK_ZONES; ++zone) {
            unsigned row = zone / DESK_SIDE;
            unsigned col = zone % DESK_SIDE;
            unsigned laptop_col = scene == SCENE_MOVED_LAPTOP ? 2 : 1;
            bool laptop = row >= 1 && row <= 2 && col >= laptop_col && col <= laptop_col + 1;
            bool charger = scene == SCENE_CHARGER && row == 3 && (col == 4 || col == 5);
            unsigned mm = laptop ? 1170 : charger ? 1168 : 1200;
            samples->frames[f].mm[zone] = scene == SCENE_DROPOUT && zone == 63
                ? 0 : (uint16_t)(mm + f - 2);
        }
    }
}
