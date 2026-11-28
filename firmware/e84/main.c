#include "cybsp.h"
#include "cy_pdl.h"
#include "retarget_io_init.h"
#include "room_board.h"

#include <stdio.h>

static volatile uint32_t ticks_ms;

void SysTick_Handler(void)
{
    ++ticks_ms;
}

static void show_status(unsigned pattern)
{
    static unsigned previous;

    if (previous != pattern) {
        Cy_GPIO_Write(CYBSP_USER_LED1_PORT, CYBSP_USER_LED1_PIN,
                      (pattern & ROOM_LED_RED) ? CYBSP_LED_STATE_ON : CYBSP_LED_STATE_OFF);
        Cy_GPIO_Write(CYBSP_USER_LED2_PORT, CYBSP_USER_LED2_PIN,
                      (pattern & ROOM_LED_GREEN) ? CYBSP_LED_STATE_ON : CYBSP_LED_STATE_OFF);
        Cy_GPIO_Write(CYBSP_USER_LED3_PORT, CYBSP_USER_LED3_PIN,
                      (pattern & ROOM_LED_BLUE) ? CYBSP_LED_STATE_ON : CYBSP_LED_STATE_OFF);
        previous = pattern;
    }
}

int main(void)
{
    if (cybsp_init() != CY_RSLT_SUCCESS)
        handle_app_error();

    __enable_irq();
    init_retarget_io();
    SystemCoreClockUpdate();
    if (SystemCoreClock < 1000u || SysTick_Config(SystemCoreClock / 1000u) != 0)
        handle_app_error();

    room_board_hardware()->on_board = true;

    /* Brief R -> G -> B startup sweep confirms firmware boot on camera. */
    const unsigned sweep[] = {ROOM_LED_RED, ROOM_LED_GREEN, ROOM_LED_BLUE};
    for (unsigned i = 0; i < 3u; ++i) {
        uint32_t start = ticks_ms;
        show_status(sweep[i]);
        while ((uint32_t)(ticks_ms - start) < 120u) {
        }
    }

    for (;;) {
        uint32_t now = ticks_ms;
        room_board_step(now,
                        Cy_GPIO_Read(CYBSP_SW2_PORT, CYBSP_SW2_PIN) == CYBSP_BTN_PRESSED,
                        Cy_GPIO_Read(CYBSP_SW4_PORT, CYBSP_SW4_PIN) == CYBSP_BTN_PRESSED);

        uint32_t byte = Cy_SCB_UART_Get(CYBSP_DEBUG_UART_HW);
        if (byte != CY_SCB_UART_RX_NO_DATA) {
            const char *reply = room_board_receive(now, (unsigned char)byte);
            if (reply) {
                puts(reply);
                fflush(stdout);
            }
        }

        show_status(room_board_leds());
    }
}
