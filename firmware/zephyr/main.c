#include <zephyr/device.h>
#include <zephyr/drivers/entropy.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/drivers/watchdog.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#include "protocol.h"
#include "room_board.h"

#define CAPSENSE_I2C_ADDR 0x08u
#define TOF_I2C_ADDR      0x29u

static const struct device *const serial = DEVICE_DT_GET(DT_CHOSEN(zephyr_console));
static const struct device *const trng = DEVICE_DT_GET_OR_NULL(DT_CHOSEN(zephyr_entropy));
static const struct device *const i2c_bus = DEVICE_DT_GET_OR_NULL(DT_NODELABEL(i2c0));
static const struct device *const imu = DEVICE_DT_GET_OR_NULL(DT_ALIAS(accel0));
static const struct device *const wdt = DEVICE_DT_GET_OR_NULL(DT_ALIAS(watchdog0));

static const struct gpio_dt_spec advance = GPIO_DT_SPEC_GET(DT_ALIAS(sw0), gpios);
static const struct gpio_dt_spec find = GPIO_DT_SPEC_GET(DT_ALIAS(last_look_sw4), gpios);
static const struct gpio_dt_spec leds[] = {
    GPIO_DT_SPEC_GET(DT_ALIAS(led0), gpios),
    GPIO_DT_SPEC_GET(DT_ALIAS(led1), gpios),
    GPIO_DT_SPEC_GET(DT_ALIAS(led2), gpios),
};
static const unsigned led_masks[] = {ROOM_LED_RED, ROOM_LED_GREEN, ROOM_LED_BLUE};

static uint32_t isqrt_u32(uint32_t value)
{
    uint32_t root = 0;
    uint32_t bit = UINT32_C(1) << 30;
    while (bit > value)
        bit >>= 2;
    while (bit != 0) {
        if (value >= root + bit) {
            value -= root + bit;
            root = (root >> 1) + bit;
        } else {
            root >>= 1;
        }
        bit >>= 2;
    }
    return root;
}

static int32_t accel_to_mg(const struct sensor_value *v)
{
    int32_t milli_ms2 = v->val1 * 1000 + v->val2 / 1000;
    if (milli_ms2 > 200000)
        milli_ms2 = 200000;
    else if (milli_ms2 < -200000)
        milli_ms2 = -200000;
    return (milli_ms2 * 1000) / 9807;
}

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

static void refresh_trng(RoomHardware *hw)
{
    if (!trng || !device_is_ready(trng))
        return;
    uint32_t word = 0;
    if (entropy_get_entropy(trng, (uint8_t *)&word, sizeof word) == 0) {
        room_board_seed_entropy(word);
        hw->trng_ok = true;
    }
}

static void init_imu(RoomHardware *hw)
{
    if (!imu || !device_is_ready(imu))
        return;
    struct sensor_value full_scale = {.val1 = 2, .val2 = 0};
    struct sensor_value oversampling = {.val1 = 1, .val2 = 0};
    struct sensor_value freq = {.val1 = 50, .val2 = 0};
    (void)sensor_attr_set(imu, SENSOR_CHAN_ACCEL_XYZ, SENSOR_ATTR_FULL_SCALE, &full_scale);
    (void)sensor_attr_set(imu, SENSOR_CHAN_ACCEL_XYZ, SENSOR_ATTR_OVERSAMPLING, &oversampling);
    (void)sensor_attr_set(imu, SENSOR_CHAN_ACCEL_XYZ, SENSOR_ATTR_SAMPLING_FREQUENCY, &freq);
    hw->imu_ok = true;
}

static int init_watchdog(RoomHardware *hw)
{
    if (!wdt || !device_is_ready(wdt))
        return -1;
    struct wdt_timeout_cfg cfg = {
        .window = {.min = 0u, .max = 4000u},
        .callback = NULL,
        .flags = WDT_FLAG_RESET_SOC,
    };
    int channel = wdt_install_timeout(wdt, &cfg);
    if (channel < 0)
        return -1;
    if (wdt_setup(wdt, WDT_OPT_PAUSE_HALTED_BY_DBG) != 0)
        return -1;
    hw->watchdog_ok = true;
    return channel;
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

    RoomHardware *hw = room_board_hardware();
    hw->on_board = true;

    /* Brief R -> G -> B startup sweep confirms firmware boot on camera. */
    const unsigned sweep[] = {ROOM_LED_RED, ROOM_LED_GREEN, ROOM_LED_BLUE};
    for (size_t i = 0; i < ARRAY_SIZE(sweep); ++i) {
        (void)show_status(sweep[i]);
        k_msleep(120);
    }

    refresh_trng(hw);
    init_imu(hw);

    uint8_t capsense_base[3] = {0};
    bool capsense_ready = false;
    uint8_t capsense_errors = 0;
    if (i2c_bus && device_is_ready(i2c_bus)) {
        if (i2c_read(i2c_bus, capsense_base, sizeof capsense_base, CAPSENSE_I2C_ADDR) == 0) {
            hw->capsense_ok = true;
            capsense_ready = true;
        }
        uint8_t probe = 0;
        hw->tof_ok = (i2c_read(i2c_bus, &probe, 1u, TOF_I2C_ADDR) == 0);
    }

    int wdt_channel = init_watchdog(hw);

    uint32_t last_trng_ms = 0;
    uint32_t last_imu_ms = 0;
    uint32_t last_capsense_ms = 0;
    uint32_t last_wdt_ms = 0;
    uint32_t last_bump_ms = 0;
    uint32_t imu_baseline_mg = 1000u;
    bool imu_calibrated = false;
    bool cs_btn0 = false;
    bool cs_btn1 = false;

    unsigned previous = 0;
    for (;;) {
        uint32_t now = k_uptime_get_32();

        if (wdt_channel >= 0 && (uint32_t)(now - last_wdt_ms) >= 250u) {
            (void)wdt_feed(wdt, wdt_channel);
            last_wdt_ms = now;
        }

        if (hw->trng_ok && (uint32_t)(now - last_trng_ms) >= 10000u) {
            refresh_trng(hw);
            last_trng_ms = now;
        }

        if (hw->imu_ok && (uint32_t)(now - last_imu_ms) >= 100u) {
            last_imu_ms = now;
            if (sensor_sample_fetch_chan(imu, SENSOR_CHAN_ACCEL_XYZ) == 0) {
                struct sensor_value acc[3];
                if (sensor_channel_get(imu, SENSOR_CHAN_ACCEL_XYZ, acc) == 0) {
                    int32_t ax = accel_to_mg(&acc[0]);
                    int32_t ay = accel_to_mg(&acc[1]);
                    int32_t az = accel_to_mg(&acc[2]);
                    uint32_t sq = (uint32_t)(ax * ax) + (uint32_t)(ay * ay) + (uint32_t)(az * az);
                    uint32_t mag = isqrt_u32(sq);
                    hw->imu_mg = mag;
                    if (!imu_calibrated && mag > 500u && mag < 1600u) {
                        imu_baseline_mg = mag;
                        imu_calibrated = true;
                    } else if (imu_calibrated) {
                        uint32_t delta = mag > imu_baseline_mg ? (mag - imu_baseline_mg)
                                                               : (imu_baseline_mg - mag);
                        if (delta > 260u && (uint32_t)(now - last_bump_ms) >= 600u) {
                            ++hw->imu_bumps;
                            last_bump_ms = now;
                        }
                    }
                }
            }
        }

        if (capsense_ready && (uint32_t)(now - last_capsense_ms) >= 50u) {
            last_capsense_ms = now;
            uint8_t buf[3] = {0};
            if (i2c_read(i2c_bus, buf, sizeof buf, CAPSENSE_I2C_ADDR) == 0) {
                capsense_errors = 0;
                cs_btn0 = (buf[0] != capsense_base[0]);
                cs_btn1 = (buf[1] != capsense_base[1]);
            } else {
                cs_btn0 = false;
                cs_btn1 = false;
                if (++capsense_errors >= 5u) {
                    capsense_ready = false;
                    hw->capsense_ok = false;
                }
            }
        }

        int advance_level = gpio_pin_get_dt(&advance);
        int find_level = gpio_pin_get_dt(&find);
        if (advance_level < 0 || find_level < 0) {
            rc = advance_level < 0 ? advance_level : find_level;
            printk("Last Look: button read failed (%d)\n", rc);
            return rc;
        }
        room_board_step(now, (advance_level != 0) || cs_btn0, (find_level != 0) || cs_btn1);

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
