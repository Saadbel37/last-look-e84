#ifndef SENSOR_HAL_H
#define SENSOR_HAL_H

#include "desk.h"

typedef enum { SCENE_UNCHANGED, SCENE_CHARGER, SCENE_MOVED_LAPTOP, SCENE_DROPOUT } DeskScene;

void sim_depth_samples(DeskScene scene, DepthSamples *samples);

#endif
