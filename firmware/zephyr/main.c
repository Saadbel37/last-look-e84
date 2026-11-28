#include <zephyr/device.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#include "protocol.h"
#include "room_board.h"

static const struct device *const serial = DEVICE_DT_GET(DT_CHOSEN(zephyr_console));
static const struct gpio_dt_spec advance = GPIO_DT_SPEC_GET(DT_ALIAS(sw0), gpios);
static const struct gpio_dt_spec find = GPIO_DT_SPEC_GET(DT_ALIAS(last_look_sw4), gpios);
static const struct gpio_dt_spec leds[] = {
    GPIO_DT_SPEC_GET(DT_ALIAS(led0), gpios),
    GPIO_DT_SPEC_GET(DT_ALIAS(led1), gpios),
    GPIO_DT_SPEC_GET(DT_ALIAS(led2), gpios),
};
static const unsigned led_masks[] = {ROOM_LED_RED, ROOM_LED_GREEN, ROOM_LED_BLUE};

static int configure_gpio(const struct gpio_dt_spec *pin, gpio_flags_t flags)
{
    if (!gpio_is_ready_dt(pin))
        return -ENODEV;
    return gpio_pin_configure_dt(pin, flags);
}

static int configure_board(void)
{
    int rc = configure_gpio(&advance, GPIO_INPUT);
    if (rc == 0)
        rc = configure_gpio(&find, GPIO_INPUT);
    for (size_t i = 0; rc == 0 && i < ARRAY_SIZE(leds); ++i)
        rc = configure_gpio(&leds[i], GPIO_OUTPUT_INACTIVE);
    return rc;
}

static int show_status(unsigned pattern)
{
    for (size_t i = 0; i < ARRAY_SIZE(leds); ++i) {
        int rc = gpio_pin_set_dt(&leds[i], (pattern & led_masks[i]) != 0);
        if (rc != 0)
            return rc;
    }
    return 0;
}

int main(void)
{
    if (!device_is_ready(serial)) {
        printk("Last Look: KitProg3 UART unavailable\n");
        return -ENODEV;
    }

    int rc = configure_board();
    if (rc != 0) {
        printk("Last Look: GPIO setup failed (%d)\n", rc);
        return rc;
    }

    unsigned previous = 0;
    for (;;) {
        int advance_level = gpio_pin_get_dt(&advance);
        int find_level = gpio_pin_get_dt(&find);
        if (advance_level < 0 || find_level < 0) {
            rc = advance_level < 0 ? advance_level : find_level;
            printk("Last Look: button read failed (%d)\n", rc);
            return rc;
        }
        room_board_step(k_uptime_get_32(), advance_level != 0, find_level != 0);

        for (size_t i = 0; i < COMMAND_CAPACITY; ++i) {
            unsigned char byte;
            rc = uart_poll_in(serial, &byte);
            if (rc == -1)
                break;
            if (rc != 0) {
                printk("Last Look: UART read failed (%d)\n", rc);
                return rc;
            }
            const char *reply = room_board_receive(k_uptime_get_32(), byte);
            if (reply) {
                for (; *reply; ++reply)
                    uart_poll_out(serial, (unsigned char)*reply);
                uart_poll_out(serial, '\n');
            }
        }

        unsigned pattern = room_board_leds();
        if (previous != pattern) {
            rc = show_status(pattern);
            if (rc != 0) {
                printk("Last Look: LED update failed (%d)\n", rc);
                return rc;
            }
            previous = pattern;
        }
        k_msleep(1);
    }
}
