#ifndef LAST_LOOK_LVGL_H
#define LAST_LOOK_LVGL_H

/* Initializes the 800x480 4.3" Last Look E84 visual room kiosk on LVGL v9.5+
 * and starts a 50 ms timer that polls KitProg3 UART, SW2/SW4 buttons, and
 * updates the on-board RGB status LED.
 */
void last_look_lvgl_init(void);

#endif
