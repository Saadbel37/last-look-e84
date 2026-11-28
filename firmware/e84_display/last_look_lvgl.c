#include "last_look_lvgl.h"
#include "room_board.h"

#include "lvgl.h"

#if !defined(LAST_LOOK_LVGL_HOST_CHECK)
#include "cybsp.h"
#include "cy_pdl.h"
#endif

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

/* 800x480 visual room kiosk palette */
#define COL_BG          lv_color_hex(0x0B1320)
#define COL_CARD        lv_color_hex(0x131F30)
#define COL_CARD_BORDER lv_color_hex(0x273A52)
#define COL_TEXT        lv_color_hex(0xF3F7FC)
#define COL_MUTED       lv_color_hex(0x9CB2CA)
#define COL_FREE        lv_color_hex(0x059669)
#define COL_FREE_DARK   lv_color_hex(0x064E3B)
#define COL_WAIT        lv_color_hex(0x2563EB)
#define COL_WAIT_DARK   lv_color_hex(0x1E3A8A)
#define COL_ACTIVE      lv_color_hex(0x0D9488)
#define COL_ACTIVE_DARK lv_color_hex(0x134E4A)
#define COL_ALERT       lv_color_hex(0xD97706)
#define COL_ALERT_DARK  lv_color_hex(0x78350F)
#define COL_DANGER      lv_color_hex(0xDC2626)
#define COL_UNCERTAIN   lv_color_hex(0x7C3AED)
#define COL_LAPTOP      lv_color_hex(0x1D4ED8)
#define COL_CELL_IDLE   lv_color_hex(0x1E293B)
#define COL_WHITE       lv_color_hex(0xFFFFFF)
#define COL_QR_DARK     lv_color_hex(0x0B1320)

enum {
    VIEW_FREE = 0,
    VIEW_WAIT = 1,
    VIEW_ACTIVE = 2,
    VIEW_ALERT = 3,
};

typedef struct {
    lv_obj_t *header;
    lv_obj_t *status_pill;
    lv_obj_t *status_pill_label;
    lv_obj_t *privacy_badge;

    lv_obj_t *left_free;
    lv_obj_t *left_wait;
    lv_obj_t *left_active;
    lv_obj_t *left_alert;

    lv_obj_t *right_free;
    lv_obj_t *right_wait;
    lv_obj_t *right_active;
    lv_obj_t *right_alert;

    /* WAIT_CHECKIN widgets */
    lv_obj_t *qr_widget;
    lv_obj_t *qr_code_label;
    lv_obj_t *grace_bar;
    lv_obj_t *grace_text;

    /* ACTIVE widgets */
    lv_obj_t *active_arc;
    lv_obj_t *active_time_label;
    lv_obj_t *active_method_label;
    lv_obj_t *active_found_btn;
    lv_obj_t *active_ticket_label;
    uint32_t active_total_sec;

    /* FREE widgets */
    lv_obj_t *free_release_label;
    lv_obj_t *free_ticket_label;

    /* ALERT widgets */
    lv_obj_t *desk_cells[DESK_ZONES];
    lv_obj_t *alert_headline;
    lv_obj_t *alert_detail;

    /* Footer */
    lv_obj_t *footer_uptime;

    int last_view;
    uint32_t last_token;
    uint32_t last_grace;
    uint32_t last_remaining;
    uint32_t last_uptime;
    DeskStatus last_diff;
    uint64_t last_changed_mask;
    CheckinMethod last_method;
    ReleaseReason last_release;
    bool last_can_found;
    bool last_ticket_open;
    uint32_t last_ticket_id;
    RoomMode last_mode;
} KioskUi;

static KioskUi ui;

static void format_mmss(uint32_t total_sec, char *buf, size_t size)
{
    uint32_t m = total_sec / 60u;
    uint32_t s = total_sec % 60u;
    (void)snprintf(buf, size, "%02lu:%02lu", (unsigned long)m, (unsigned long)s);
}

static bool is_baseline_laptop_cell(unsigned row, unsigned col)
{
    return (row == 1u || row == 2u) && (col >= 2u && col <= 4u);
}

static bool has_desk_alert(const Room *r)
{
    return r->desk.status == DESK_POSSIBLE_ITEM ||
           r->desk.status == DESK_UNCERTAIN_CHANGE ||
           r->desk.status == DESK_SENSOR_UNCERTAIN;
}

static unsigned count_changed_zones(uint64_t mask, unsigned *first_row, unsigned *first_col)
{
    unsigned count = 0u;
    for (unsigned idx = 0u; idx < DESK_ZONES; ++idx) {
        if ((mask & (1ULL << idx)) != 0u) {
            if (count == 0u) {
                *first_row = idx / DESK_SIDE;
                *first_col = idx % DESK_SIDE;
            }
            ++count;
        }
    }
    return count;
}

static void sync_board_leds(unsigned pattern)
{
#if !defined(LAST_LOOK_LVGL_HOST_CHECK) && defined(CYBSP_USER_LED1_PORT)
    static unsigned prev = 0xFFu;
    if (prev == pattern)
        return;
    Cy_GPIO_Write(CYBSP_USER_LED1_PORT, CYBSP_USER_LED1_PIN,
                  (pattern & ROOM_LED_RED) ? CYBSP_LED_STATE_ON : CYBSP_LED_STATE_OFF);
    Cy_GPIO_Write(CYBSP_USER_LED2_PORT, CYBSP_USER_LED2_PIN,
                  (pattern & ROOM_LED_GREEN) ? CYBSP_LED_STATE_ON : CYBSP_LED_STATE_OFF);
    Cy_GPIO_Write(CYBSP_USER_LED3_PORT, CYBSP_USER_LED3_PIN,
                  (pattern & ROOM_LED_BLUE) ? CYBSP_LED_STATE_ON : CYBSP_LED_STATE_OFF);
    prev = pattern;
#else
    (void)pattern;
#endif
}

static void poll_hardware_io(uint32_t now_ms)
{
    bool sw2 = false;
    bool sw4 = false;
#if !defined(LAST_LOOK_LVGL_HOST_CHECK) && defined(CYBSP_SW2_PORT)
    sw2 = (Cy_GPIO_Read(CYBSP_SW2_PORT, CYBSP_SW2_PIN) == CYBSP_BTN_PRESSED);
#endif
#if !defined(LAST_LOOK_LVGL_HOST_CHECK) && defined(CYBSP_SW4_PORT)
    sw4 = (Cy_GPIO_Read(CYBSP_SW4_PORT, CYBSP_SW4_PIN) == CYBSP_BTN_PRESSED);
#endif

    room_board_step(now_ms, sw2, sw4);

#if !defined(LAST_LOOK_LVGL_HOST_CHECK) && defined(CYBSP_DEBUG_UART_HW)
    for (unsigned i = 0u; i < 64u; ++i) {
        uint32_t byte = Cy_SCB_UART_Get(CYBSP_DEBUG_UART_HW);
        if (byte == CY_SCB_UART_RX_NO_DATA)
            break;
        const char *reply = room_board_receive(now_ms, (unsigned char)byte);
        if (reply) {
            puts(reply);
            fflush(stdout);
        }
    }
#endif

    sync_board_leds(room_board_leds());
}

static void style_card(lv_obj_t *obj, int32_t w, int32_t h, lv_color_t bg)
{
    lv_obj_set_size(obj, w, h);
    lv_obj_set_style_bg_color(obj, bg, 0);
    lv_obj_set_style_bg_opa(obj, LV_OPA_COVER, 0);
    lv_obj_set_style_border_color(obj, COL_CARD_BORDER, 0);
    lv_obj_set_style_border_width(obj, 2, 0);
    lv_obj_set_style_radius(obj, 18, 0);
    lv_obj_set_style_pad_all(obj, 18, 0);
    lv_obj_remove_flag(obj, LV_OBJ_FLAG_SCROLLABLE);
}

static lv_obj_t *make_button(lv_obj_t *parent, const char *text, int32_t w, int32_t h,
                             lv_color_t bg, lv_event_cb_t cb)
{
    lv_obj_t *btn = lv_button_create(parent);
    lv_obj_set_size(btn, w, h);
    lv_obj_set_style_bg_color(btn, bg, 0);
    lv_obj_set_style_bg_opa(btn, LV_OPA_COVER, 0);
    lv_obj_set_style_radius(btn, 14, 0);
    lv_obj_set_style_border_width(btn, 0, 0);
    lv_obj_set_style_shadow_width(btn, 0, 0);
    lv_obj_add_event_cb(btn, cb, LV_EVENT_CLICKED, NULL);

    lv_obj_t *lbl = lv_label_create(btn);
    lv_label_set_text(lbl, text);
    lv_obj_set_style_text_color(lbl, COL_WHITE, 0);
    lv_obj_set_style_text_font(lbl, &lv_font_montserrat_20, 0);
    lv_obj_center(lbl);
    return btn;
}

static void set_visible(lv_obj_t *obj, bool show)
{
    if (show)
        lv_obj_remove_flag(obj, LV_OBJ_FLAG_HIDDEN);
    else
        lv_obj_add_flag(obj, LV_OBJ_FLAG_HIDDEN);
}

static void refresh_ui(bool force);

static void run_touch_cmd(const char *cmd_json)
{
    (void)room_board_command(lv_tick_get(), cmd_json);
    sync_board_leds(room_board_leds());
    refresh_ui(true);
}

static void on_book_120(lv_event_t *e) { (void)e; run_touch_cmd("{\"cmd\":\"BOOK\",\"duration_min\":120,\"demo_scale\":true}"); }
static void on_book_30(lv_event_t *e)  { (void)e; run_touch_cmd("{\"cmd\":\"BOOK\",\"duration_min\":30,\"demo_scale\":true}"); }
static void on_checkin(lv_event_t *e)  { (void)e; run_touch_cmd("{\"cmd\":\"CHECKIN\",\"method\":\"CAPSENSE\"}"); }
static void on_end_early(lv_event_t *e){ (void)e; run_touch_cmd("{\"cmd\":\"SIM_EVENT\",\"type\":\"EARLY_LEAVE\"}"); }
static void on_charger(lv_event_t *e)  { (void)e; run_touch_cmd("{\"cmd\":\"SIM_EVENT\",\"type\":\"LEAVE_WITH_ITEM\"}"); }
static void on_found(lv_event_t *e)    { (void)e; run_touch_cmd("{\"cmd\":\"PEER_DECLARE_LOST\",\"location\":\"FLOOR_UNDER_TABLE\"}"); }
static void on_dismiss(lv_event_t *e)  { (void)e; run_touch_cmd("{\"cmd\":\"CAPSENSE_DISMISS\"}"); }

static void update_desk_grid(const Room *r)
{
    lv_color_t highlight = COL_ALERT;
    if (r->desk.status == DESK_UNCERTAIN_CHANGE)
        highlight = COL_UNCERTAIN;
    else if (r->desk.status == DESK_SENSOR_UNCERTAIN)
        highlight = COL_DANGER;

    for (unsigned idx = 0u; idx < DESK_ZONES; ++idx) {
        unsigned row = idx / DESK_SIDE;
        unsigned col = idx % DESK_SIDE;
        lv_color_t cell_col = COL_CELL_IDLE;
        if ((r->desk.changed & (1ULL << idx)) != 0u)
            cell_col = highlight;
        else if (is_baseline_laptop_cell(row, col))
            cell_col = COL_LAPTOP;
        lv_obj_set_style_bg_color(ui.desk_cells[idx], cell_col, 0);
    }
}

static void refresh_ui(bool force)
{
    const Room *r = room_board_state();
    int view = VIEW_FREE;
    if (r->state == ROOM_RESERVED_WAITING)
        view = VIEW_WAIT;
    else if (r->state == ROOM_ACTIVE)
        view = VIEW_ACTIVE;
    else if (has_desk_alert(r))
        view = VIEW_ALERT;

    bool can_found = room_can_report(r);

    bool changed = force ||
                   view != ui.last_view ||
                   r->checkin_token != ui.last_token ||
                   r->grace_remaining_sec != ui.last_grace ||
                   r->booking_remaining_sec != ui.last_remaining ||
                   r->desk.status != ui.last_diff ||
                   r->desk.changed != ui.last_changed_mask ||
                   r->checkin_method != ui.last_method ||
                   r->last_release != ui.last_release ||
                   can_found != ui.last_can_found ||
                   r->ticket_open != ui.last_ticket_open ||
                   r->ticket_id != ui.last_ticket_id ||
                   r->mode != ui.last_mode ||
                   r->hw.uptime_sec != ui.last_uptime;

    if (!changed)
        return;

    if (view == VIEW_ACTIVE && (ui.last_view != VIEW_ACTIVE || r->booking_remaining_sec > ui.active_total_sec)) {
        ui.active_total_sec = r->booking_remaining_sec > 0u ? r->booking_remaining_sec : 1u;
    }

    /* Header theme & status pill */
    if (force || view != ui.last_view || r->mode != ui.last_mode) {
        lv_color_t hdr_bg = COL_FREE_DARK;
        lv_color_t pill_bg = COL_FREE;
        const char *pill_txt = "FREE";

        if (view == VIEW_WAIT) {
            hdr_bg = COL_WAIT_DARK;
            pill_bg = COL_WAIT;
            pill_txt = "CHECK-IN REQUIRED";
        } else if (view == VIEW_ACTIVE) {
            hdr_bg = COL_ACTIVE_DARK;
            pill_bg = COL_ACTIVE;
            pill_txt = "IN USE";
        } else if (view == VIEW_ALERT) {
            hdr_bg = COL_ALERT_DARK;
            pill_bg = COL_ALERT;
            pill_txt = "FREE - CHECK DESK";
        }

        lv_obj_set_style_bg_color(ui.header, hdr_bg, 0);
        lv_obj_set_style_bg_color(ui.status_pill, pill_bg, 0);
        lv_label_set_text(ui.status_pill_label, pill_txt);
        lv_label_set_text(ui.privacy_badge,
                          r->mode == ROOM_EMPTY_ROOM_AI
                              ? "MIC OFF | 0 B MEDIA | AI OPT-IN"
                              : "MIC OFF | NO CAMERA | 0 B MEDIA");

        set_visible(ui.left_free, view == VIEW_FREE);
        set_visible(ui.right_free, view == VIEW_FREE);
        set_visible(ui.left_wait, view == VIEW_WAIT);
        set_visible(ui.right_wait, view == VIEW_WAIT);
        set_visible(ui.left_active, view == VIEW_ACTIVE);
        set_visible(ui.right_active, view == VIEW_ACTIVE);
        set_visible(ui.left_alert, view == VIEW_ALERT);
        set_visible(ui.right_alert, view == VIEW_ALERT);
    }

    char buf[120];

    if (view == VIEW_FREE) {
        const char *rel = "Ready for the next campus study group.";
        if (r->last_release == RELEASE_NO_SHOW)
            rel = "Auto-released: no check-in within the 5% grace window.";
        else if (r->last_release == RELEASE_EARLY_FINISH)
            rel = "Released early by previous group. Desk checked clean.";
        else if (r->last_release == RELEASE_END_OF_SLOT)
            rel = "Previous booking ended. Desk ready.";
        lv_label_set_text(ui.free_release_label, rel);

        if (r->ticket_open) {
            (void)snprintf(buf, sizeof buf, "Found Ticket #%04lu open (Floor / Under Table)",
                           (unsigned long)r->ticket_id);
            lv_label_set_text(ui.free_ticket_label, buf);
            set_visible(ui.free_ticket_label, true);
        } else {
            set_visible(ui.free_ticket_label, false);
        }
    } else if (view == VIEW_WAIT) {
        if (force || r->checkin_token != ui.last_token || view != ui.last_view) {
            uint32_t tok = r->checkin_token % 1000000u;
            char payload[32];
            (void)snprintf(payload, sizeof payload, "LASTLOOK:2B:%06lu", (unsigned long)tok);
#if LV_USE_QRCODE
            (void)lv_qrcode_update(ui.qr_widget, payload, (uint32_t)strlen(payload));
#else
            (void)payload;
#endif
            (void)snprintf(buf, sizeof buf, "%03lu %03lu",
                           (unsigned long)(tok / 1000u), (unsigned long)(tok % 1000u));
            lv_label_set_text(ui.qr_code_label, buf);
        }
        uint32_t total = r->grace_total_sec ? r->grace_total_sec : 1u;
        int32_t pct = (int32_t)((r->grace_remaining_sec * 100u) / total);
        lv_bar_set_value(ui.grace_bar, pct, LV_ANIM_OFF);
        (void)snprintf(buf, sizeof buf, "%lus left (5%% of %lumin slot)",
                       (unsigned long)r->grace_remaining_sec,
                       (unsigned long)r->duration_min);
        lv_label_set_text(ui.grace_text, buf);
    } else if (view == VIEW_ACTIVE) {
        uint32_t total_sec = ui.active_total_sec ? ui.active_total_sec : 1u;
        int32_t pct = (int32_t)((r->booking_remaining_sec * 100u) / total_sec);
        lv_arc_set_value(ui.active_arc, pct);
        format_mmss(r->booking_remaining_sec, buf, sizeof buf);
        lv_label_set_text(ui.active_time_label, buf);

        const char *mtxt = "Confirmed on board (Touch / CAPSENSE)";
        if (r->checkin_method == CHECKIN_QR_TOKEN)
            mtxt = "Confirmed via Display QR Code";
        else if (r->checkin_method == CHECKIN_BLE_PROXIMITY)
            mtxt = "Confirmed via BLE Proximity";
        lv_label_set_text(ui.active_method_label, mtxt);
        set_visible(ui.active_found_btn, can_found);

        if (r->ticket_open) {
            (void)snprintf(buf, sizeof buf, "Peer Ticket #%04lu logged (Prev Slot #%lu)",
                           (unsigned long)r->ticket_id,
                           (unsigned long)r->ticket_slot);
            lv_label_set_text(ui.active_ticket_label, buf);
            set_visible(ui.active_ticket_label, true);
        } else {
            set_visible(ui.active_ticket_label, false);
        }
    } else if (view == VIEW_ALERT) {
        update_desk_grid(r);
        if (r->desk.status == DESK_UNCERTAIN_CHANGE) {
            lv_label_set_text(ui.alert_headline, "Desk Surface Shifted");
            lv_label_set_text(ui.alert_detail,
                              "An existing item may have been nudged. Please glance at the desk. Room stays FREE.");
        } else if (r->desk.status == DESK_SENSOR_UNCERTAIN) {
            lv_label_set_text(ui.alert_headline, "Quick Visual Check");
            lv_label_set_text(ui.alert_detail,
                              "Depth sensor dropout or unverified empty room. Check desk before leaving.");
        } else {
            lv_label_set_text(ui.alert_headline, "Possible Item Left Behind!");
            unsigned first_r = 0u, first_c = 0u;
            unsigned count = count_changed_zones(r->desk.changed, &first_r, &first_c);
            if (count > 0u) {
                (void)snprintf(buf, sizeof buf,
                               "%u new desk zone(s) >12 mm (e.g. [%u,%u]). Room laptop ignored. Room stays FREE.",
                               count, first_r, first_c);
                lv_label_set_text(ui.alert_detail, buf);
            } else {
                lv_label_set_text(ui.alert_detail,
                                  "Possible floor/desk item detected. Room remains FREE for the next group.");
            }
        }
    }

    char up[16];
    format_mmss(r->hw.uptime_sec, up, sizeof up);
    (void)snprintf(buf, sizeof buf, "Uptime %s | KitProg3 UART 115200", up);
    lv_label_set_text(ui.footer_uptime, buf);

    ui.last_view = view;
    ui.last_token = r->checkin_token;
    ui.last_grace = r->grace_remaining_sec;
    ui.last_remaining = r->booking_remaining_sec;
    ui.last_uptime = r->hw.uptime_sec;
    ui.last_diff = r->desk.status;
    ui.last_changed_mask = r->desk.changed;
    ui.last_method = r->checkin_method;
    ui.last_release = r->last_release;
    ui.last_can_found = can_found;
    ui.last_ticket_open = r->ticket_open;
    ui.last_ticket_id = r->ticket_id;
    ui.last_mode = r->mode;
}

static void last_look_tick_cb(lv_timer_t *timer)
{
    (void)timer;
    poll_hardware_io(lv_tick_get());
    refresh_ui(false);
}

static void build_free_cards(lv_obj_t *stage)
{
    ui.left_free = lv_obj_create(stage);
    style_card(ui.left_free, 344, 316, COL_CARD);
    lv_obj_set_pos(ui.left_free, 16, 10);

    lv_obj_t *ring = lv_obj_create(ui.left_free);
    lv_obj_set_size(ring, 148, 148);
    lv_obj_set_style_radius(ring, LV_RADIUS_CIRCLE, 0);
    lv_obj_set_style_bg_color(ring, COL_FREE_DARK, 0);
    lv_obj_set_style_border_color(ring, COL_FREE, 0);
    lv_obj_set_style_border_width(ring, 6, 0);
    lv_obj_align(ring, LV_ALIGN_TOP_MID, 0, 12);
    lv_obj_remove_flag(ring, LV_OBJ_FLAG_SCROLLABLE);

    lv_obj_t *open_lbl = lv_label_create(ring);
    lv_label_set_text(open_lbl, "OPEN");
    lv_obj_set_style_text_color(open_lbl, COL_WHITE, 0);
    lv_obj_set_style_text_font(open_lbl, &lv_font_montserrat_32, 0);
    lv_obj_center(open_lbl);

    lv_obj_t *sub = lv_label_create(ui.left_free);
    lv_label_set_text(sub, "Study Room 2B Ready");
    lv_obj_set_style_text_color(sub, COL_TEXT, 0);
    lv_obj_set_style_text_font(sub, &lv_font_montserrat_22, 0);
    lv_obj_align(sub, LV_ALIGN_BOTTOM_MID, 0, -52);

    lv_obj_t *note = lv_label_create(ui.left_free);
    lv_label_set_text(note, "8x8 desk baseline ignores\nexisting room equipment.");
    lv_obj_set_style_text_align(note, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_style_text_color(note, COL_MUTED, 0);
    lv_obj_set_style_text_font(note, &lv_font_montserrat_16, 0);
    lv_obj_align(note, LV_ALIGN_BOTTOM_MID, 0, -6);

    ui.right_free = lv_obj_create(stage);
    style_card(ui.right_free, 408, 316, COL_CARD);
    lv_obj_set_pos(ui.right_free, 376, 10);

    lv_obj_t *h = lv_label_create(ui.right_free);
    lv_label_set_text(h, "Walk-In or Book Slot");
    lv_obj_set_style_text_color(h, COL_TEXT, 0);
    lv_obj_set_style_text_font(h, &lv_font_montserrat_24, 0);
    lv_obj_align(h, LV_ALIGN_TOP_LEFT, 0, 0);

    ui.free_release_label = lv_label_create(ui.right_free);
    lv_label_set_long_mode(ui.free_release_label, LV_LABEL_LONG_MODE_WRAP);
    lv_obj_set_width(ui.free_release_label, 368);
    lv_obj_set_style_text_color(ui.free_release_label, COL_MUTED, 0);
    lv_obj_set_style_text_font(ui.free_release_label, &lv_font_montserrat_16, 0);
    lv_obj_align(ui.free_release_label, LV_ALIGN_TOP_LEFT, 0, 36);

    lv_obj_t *b120 = make_button(ui.right_free, "Book 120m (5% = 6m)", 368, 66, COL_FREE, on_book_120);
    lv_obj_align(b120, LV_ALIGN_TOP_LEFT, 0, 106);

    lv_obj_t *b30 = make_button(ui.right_free, "Quick Book 30m (5% = 90s)", 368, 56, COL_WAIT, on_book_30);
    lv_obj_align(b30, LV_ALIGN_TOP_LEFT, 0, 184);

    ui.free_ticket_label = lv_label_create(ui.right_free);
    lv_obj_set_style_text_color(ui.free_ticket_label, COL_ALERT, 0);
    lv_obj_set_style_text_font(ui.free_ticket_label, &lv_font_montserrat_16, 0);
    lv_obj_align(ui.free_ticket_label, LV_ALIGN_BOTTOM_LEFT, 0, 0);
}

static void build_wait_cards(lv_obj_t *stage)
{
    ui.left_wait = lv_obj_create(stage);
    style_card(ui.left_wait, 344, 316, COL_WHITE);
    lv_obj_set_pos(ui.left_wait, 16, 10);

#if LV_USE_QRCODE
    ui.qr_widget = lv_qrcode_create(ui.left_wait);
    lv_qrcode_set_size(ui.qr_widget, 224);
    lv_qrcode_set_dark_color(ui.qr_widget, COL_QR_DARK);
    lv_qrcode_set_light_color(ui.qr_widget, COL_WHITE);
    lv_qrcode_set_quiet_zone(ui.qr_widget, true);
    lv_obj_align(ui.qr_widget, LV_ALIGN_TOP_MID, 0, 6);
#else
    ui.qr_widget = lv_label_create(ui.left_wait);
    lv_label_set_text(ui.qr_widget, "ENABLE LV_USE_QRCODE");
    lv_obj_center(ui.qr_widget);
#endif

    lv_obj_t *scan = lv_label_create(ui.left_wait);
    lv_label_set_text(scan, "SCAN QR AT ROOM 2B DOOR");
    lv_obj_set_style_text_color(scan, COL_QR_DARK, 0);
    lv_obj_set_style_text_font(scan, &lv_font_montserrat_16, 0);
    lv_obj_align(scan, LV_ALIGN_BOTTOM_MID, 0, -4);

    ui.right_wait = lv_obj_create(stage);
    style_card(ui.right_wait, 408, 316, COL_CARD);
    lv_obj_set_pos(ui.right_wait, 376, 10);

    lv_obj_t *cap = lv_label_create(ui.right_wait);
    lv_label_set_text(cap, "ROTATING CHECK-IN CODE (30s)");
    lv_obj_set_style_text_color(cap, COL_MUTED, 0);
    lv_obj_set_style_text_font(cap, &lv_font_montserrat_14, 0);
    lv_obj_align(cap, LV_ALIGN_TOP_LEFT, 0, 0);

    ui.qr_code_label = lv_label_create(ui.right_wait);
    lv_label_set_text(ui.qr_code_label, "000 000");
    lv_obj_set_style_text_color(ui.qr_code_label, COL_WHITE, 0);
    lv_obj_set_style_text_font(ui.qr_code_label, &lv_font_montserrat_48, 0);
    lv_obj_align(ui.qr_code_label, LV_ALIGN_TOP_LEFT, 0, 26);

    ui.grace_bar = lv_bar_create(ui.right_wait);
    lv_obj_set_size(ui.grace_bar, 368, 18);
    lv_bar_set_range(ui.grace_bar, 0, 100);
    lv_obj_set_style_bg_color(ui.grace_bar, COL_CELL_IDLE, 0);
    lv_obj_set_style_bg_color(ui.grace_bar, COL_WAIT, LV_PART_INDICATOR);
    lv_obj_set_style_radius(ui.grace_bar, 9, 0);
    lv_obj_set_style_radius(ui.grace_bar, 9, LV_PART_INDICATOR);
    lv_obj_align(ui.grace_bar, LV_ALIGN_TOP_LEFT, 0, 102);

    ui.grace_text = lv_label_create(ui.right_wait);
    lv_label_set_text(ui.grace_text, "6s left (5% window)");
    lv_obj_set_style_text_color(ui.grace_text, COL_TEXT, 0);
    lv_obj_set_style_text_font(ui.grace_text, &lv_font_montserrat_20, 0);
    lv_obj_align(ui.grace_text, LV_ALIGN_TOP_LEFT, 0, 130);

    lv_obj_t *btn_in = make_button(ui.right_wait, "TAP TO CHECK IN NOW", 368, 74, COL_FREE, on_checkin);
    lv_obj_align(btn_in, LV_ALIGN_BOTTOM_LEFT, 0, -24);

    lv_obj_t *hint = lv_label_create(ui.right_wait);
    lv_label_set_text(hint, "Or press SW2 / enter code in companion app");
    lv_obj_set_style_text_color(hint, COL_MUTED, 0);
    lv_obj_set_style_text_font(hint, &lv_font_montserrat_14, 0);
    lv_obj_align(hint, LV_ALIGN_BOTTOM_LEFT, 0, 0);
}

static void build_active_cards(lv_obj_t *stage)
{
    ui.left_active = lv_obj_create(stage);
    style_card(ui.left_active, 344, 316, COL_CARD);
    lv_obj_set_pos(ui.left_active, 16, 10);

    ui.active_arc = lv_arc_create(ui.left_active);
    lv_obj_set_size(ui.active_arc, 204, 204);
    lv_arc_set_rotation(ui.active_arc, 270);
    lv_arc_set_bg_angles(ui.active_arc, 0, 360);
    lv_arc_set_range(ui.active_arc, 0, 100);
    lv_obj_remove_style(ui.active_arc, NULL, LV_PART_KNOB);
    lv_obj_remove_flag(ui.active_arc, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_arc_width(ui.active_arc, 14, LV_PART_MAIN);
    lv_obj_set_style_arc_width(ui.active_arc, 14, LV_PART_INDICATOR);
    lv_obj_set_style_arc_color(ui.active_arc, COL_CELL_IDLE, LV_PART_MAIN);
    lv_obj_set_style_arc_color(ui.active_arc, COL_ACTIVE, LV_PART_INDICATOR);
    lv_obj_align(ui.active_arc, LV_ALIGN_TOP_MID, 0, 4);

    ui.active_time_label = lv_label_create(ui.active_arc);
    lv_label_set_text(ui.active_time_label, "02:00");
    lv_obj_set_style_text_color(ui.active_time_label, COL_WHITE, 0);
    lv_obj_set_style_text_font(ui.active_time_label, &lv_font_montserrat_32, 0);
    lv_obj_center(ui.active_time_label);

    ui.active_method_label = lv_label_create(ui.left_active);
    lv_label_set_long_mode(ui.active_method_label, LV_LABEL_LONG_MODE_WRAP);
    lv_obj_set_width(ui.active_method_label, 304);
    lv_obj_set_style_text_align(ui.active_method_label, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_style_text_color(ui.active_method_label, COL_TEXT, 0);
    lv_obj_set_style_text_font(ui.active_method_label, &lv_font_montserrat_16, 0);
    lv_obj_align(ui.active_method_label, LV_ALIGN_BOTTOM_MID, 0, -8);

    ui.right_active = lv_obj_create(stage);
    style_card(ui.right_active, 408, 316, COL_CARD);
    lv_obj_set_pos(ui.right_active, 376, 10);

    lv_obj_t *h = lv_label_create(ui.right_active);
    lv_label_set_text(h, "Session Active");
    lv_obj_set_style_text_color(h, COL_TEXT, 0);
    lv_obj_set_style_text_font(h, &lv_font_montserrat_24, 0);
    lv_obj_align(h, LV_ALIGN_TOP_LEFT, 0, 0);

    lv_obj_t *b_end = make_button(ui.right_active, "End Early & Free Room", 368, 60, COL_FREE, on_end_early);
    lv_obj_align(b_end, LV_ALIGN_TOP_LEFT, 0, 46);

    lv_obj_t *b_chg = make_button(ui.right_active, "Demo: Leave Charger", 368, 56, COL_ALERT, on_charger);
    lv_obj_align(b_chg, LV_ALIGN_TOP_LEFT, 0, 118);

    ui.active_found_btn = make_button(ui.right_active, "Report Found Item (Floor)", 368, 56, COL_WAIT, on_found);
    lv_obj_align(ui.active_found_btn, LV_ALIGN_TOP_LEFT, 0, 186);

    ui.active_ticket_label = lv_label_create(ui.right_active);
    lv_obj_set_style_text_color(ui.active_ticket_label, COL_ALERT, 0);
    lv_obj_set_style_text_font(ui.active_ticket_label, &lv_font_montserrat_14, 0);
    lv_obj_align(ui.active_ticket_label, LV_ALIGN_BOTTOM_LEFT, 0, 0);
}

static void build_alert_cards(lv_obj_t *stage)
{
    ui.left_alert = lv_obj_create(stage);
    style_card(ui.left_alert, 344, 316, COL_CARD);
    lv_obj_set_pos(ui.left_alert, 16, 10);

    lv_obj_t *grid = lv_obj_create(ui.left_alert);
    lv_obj_set_size(grid, 232, 232);
    lv_obj_set_style_bg_color(grid, COL_BG, 0);
    lv_obj_set_style_border_width(grid, 0, 0);
    lv_obj_set_style_radius(grid, 10, 0);
    lv_obj_set_style_pad_all(grid, 8, 0);
    lv_obj_align(grid, LV_ALIGN_TOP_MID, 0, 0);
    lv_obj_remove_flag(grid, LV_OBJ_FLAG_SCROLLABLE);

    for (unsigned row = 0u; row < DESK_SIDE; ++row) {
        for (unsigned col = 0u; col < DESK_SIDE; ++col) {
            lv_obj_t *cell = lv_obj_create(grid);
            lv_obj_set_size(cell, 23, 23);
            lv_obj_set_pos(cell, (int32_t)(col * 27u), (int32_t)(row * 27u));
            lv_obj_set_style_radius(cell, 4, 0);
            lv_obj_set_style_border_width(cell, 0, 0);
            lv_obj_set_style_bg_color(cell, COL_CELL_IDLE, 0);
            lv_obj_set_style_bg_opa(cell, LV_OPA_COVER, 0);
            lv_obj_remove_flag(cell, LV_OBJ_FLAG_SCROLLABLE);
            ui.desk_cells[row * DESK_SIDE + col] = cell;
        }
    }

    lv_obj_t *leg = lv_label_create(ui.left_alert);
    lv_label_set_text(leg, "Blue: Room laptop (ignored)\nAmber: New item (>12 mm)");
    lv_obj_set_style_text_align(leg, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_style_text_color(leg, COL_MUTED, 0);
    lv_obj_set_style_text_font(leg, &lv_font_montserrat_14, 0);
    lv_obj_align(leg, LV_ALIGN_BOTTOM_MID, 0, 0);

    ui.right_alert = lv_obj_create(stage);
    style_card(ui.right_alert, 408, 316, COL_CARD);
    lv_obj_set_pos(ui.right_alert, 376, 10);

    ui.alert_headline = lv_label_create(ui.right_alert);
    lv_label_set_text(ui.alert_headline, "Possible Item Left Behind!");
    lv_obj_set_style_text_color(ui.alert_headline, COL_ALERT, 0);
    lv_obj_set_style_text_font(ui.alert_headline, &lv_font_montserrat_24, 0);
    lv_obj_align(ui.alert_headline, LV_ALIGN_TOP_LEFT, 0, 0);

    ui.alert_detail = lv_label_create(ui.right_alert);
    lv_label_set_long_mode(ui.alert_detail, LV_LABEL_LONG_MODE_WRAP);
    lv_obj_set_width(ui.alert_detail, 368);
    lv_obj_set_style_text_color(ui.alert_detail, COL_TEXT, 0);
    lv_obj_set_style_text_font(ui.alert_detail, &lv_font_montserrat_16, 0);
    lv_obj_align(ui.alert_detail, LV_ALIGN_TOP_LEFT, 0, 38);

    lv_obj_t *b_ok = make_button(ui.right_alert, "Got It - Dismiss Alert", 368, 64, COL_ALERT, on_dismiss);
    lv_obj_align(b_ok, LV_ALIGN_TOP_LEFT, 0, 128);

    lv_obj_t *b_next = make_button(ui.right_alert, "Book Room (120m)", 368, 56, COL_FREE, on_book_120);
    lv_obj_align(b_next, LV_ALIGN_TOP_LEFT, 0, 204);
}

void last_look_lvgl_init(void)
{
    memset(&ui, 0, sizeof ui);
    ui.last_view = -1;
    room_board_hardware()->on_board = true;

    lv_obj_t *scr = lv_screen_active();
    lv_obj_set_style_bg_color(scr, COL_BG, 0);
    lv_obj_set_style_bg_opa(scr, LV_OPA_COVER, 0);
    lv_obj_remove_flag(scr, LV_OBJ_FLAG_SCROLLABLE);

    /* Top color-coded status banner (800 x 80) */
    ui.header = lv_obj_create(scr);
    lv_obj_set_size(ui.header, 800, 80);
    lv_obj_set_pos(ui.header, 0, 0);
    lv_obj_set_style_radius(ui.header, 0, 0);
    lv_obj_set_style_border_width(ui.header, 0, 0);
    lv_obj_set_style_bg_color(ui.header, COL_FREE_DARK, 0);
    lv_obj_set_style_bg_opa(ui.header, LV_OPA_COVER, 0);
    lv_obj_set_style_pad_hor(ui.header, 20, 0);
    lv_obj_remove_flag(ui.header, LV_OBJ_FLAG_SCROLLABLE);

    lv_obj_t *room_title = lv_label_create(ui.header);
    lv_label_set_text(room_title, "ROOM 2B");
    lv_obj_set_style_text_color(room_title, COL_WHITE, 0);
    lv_obj_set_style_text_font(room_title, &lv_font_montserrat_32, 0);
    lv_obj_align(room_title, LV_ALIGN_LEFT_MID, 0, -10);

    lv_obj_t *brand = lv_label_create(ui.header);
    lv_label_set_text(brand, "LAST LOOK E84 | SMART CAMPUS");
    lv_obj_set_style_text_color(brand, COL_MUTED, 0);
    lv_obj_set_style_text_font(brand, &lv_font_montserrat_12, 0);
    lv_obj_align(brand, LV_ALIGN_LEFT_MID, 0, 18);

    ui.status_pill = lv_obj_create(ui.header);
    lv_obj_set_size(ui.status_pill, 240, 44);
    lv_obj_set_style_radius(ui.status_pill, 22, 0);
    lv_obj_set_style_border_width(ui.status_pill, 0, 0);
    lv_obj_set_style_bg_color(ui.status_pill, COL_FREE, 0);
    lv_obj_set_style_bg_opa(ui.status_pill, LV_OPA_COVER, 0);
    lv_obj_align(ui.status_pill, LV_ALIGN_CENTER, -10, 0);
    lv_obj_remove_flag(ui.status_pill, LV_OBJ_FLAG_SCROLLABLE);

    ui.status_pill_label = lv_label_create(ui.status_pill);
    lv_label_set_text(ui.status_pill_label, "FREE");
    lv_obj_set_style_text_color(ui.status_pill_label, COL_WHITE, 0);
    lv_obj_set_style_text_font(ui.status_pill_label, &lv_font_montserrat_20, 0);
    lv_obj_center(ui.status_pill_label);

    ui.privacy_badge = lv_label_create(ui.header);
    lv_label_set_text(ui.privacy_badge, "MIC OFF | NO CAMERA | 0 B MEDIA");
    lv_obj_set_style_text_color(ui.privacy_badge, COL_WHITE, 0);
    lv_obj_set_style_text_font(ui.privacy_badge, &lv_font_montserrat_12, 0);
    lv_obj_align(ui.privacy_badge, LV_ALIGN_RIGHT_MID, 0, 0);

    /* Main visual stage (800 x 336) */
    lv_obj_t *stage = lv_obj_create(scr);
    lv_obj_set_size(stage, 800, 336);
    lv_obj_set_pos(stage, 0, 80);
    lv_obj_set_style_bg_opa(stage, LV_OPA_TRANSP, 0);
    lv_obj_set_style_border_width(stage, 0, 0);
    lv_obj_set_style_pad_all(stage, 0, 0);
    lv_obj_remove_flag(stage, LV_OBJ_FLAG_SCROLLABLE);

    build_free_cards(stage);
    build_wait_cards(stage);
    build_active_cards(stage);
    build_alert_cards(stage);

    /* Footer hardware strip (800 x 64) */
    lv_obj_t *footer = lv_obj_create(scr);
    lv_obj_set_size(footer, 800, 64);
    lv_obj_set_pos(footer, 0, 416);
    lv_obj_set_style_radius(footer, 0, 0);
    lv_obj_set_style_bg_color(footer, COL_CARD, 0);
    lv_obj_set_style_bg_opa(footer, LV_OPA_COVER, 0);
    lv_obj_set_style_border_side(footer, LV_BORDER_SIDE_TOP, 0);
    lv_obj_set_style_border_color(footer, COL_CARD_BORDER, 0);
    lv_obj_set_style_border_width(footer, 2, 0);
    lv_obj_set_style_pad_hor(footer, 20, 0);
    lv_obj_remove_flag(footer, LV_OBJ_FLAG_SCROLLABLE);

    lv_obj_t *hw_lbl = lv_label_create(footer);
    lv_label_set_text(hw_lbl, "PSOC Edge E84 CM55 | 4.3\" MIPI-DSI | SW2: Book/In/End | SW4: Demo Item");
    lv_obj_set_style_text_color(hw_lbl, COL_MUTED, 0);
    lv_obj_set_style_text_font(hw_lbl, &lv_font_montserrat_14, 0);
    lv_obj_align(hw_lbl, LV_ALIGN_LEFT_MID, 0, 0);

    ui.footer_uptime = lv_label_create(footer);
    lv_label_set_text(ui.footer_uptime, "Uptime 00:00 | KitProg3 UART 115200");
    lv_obj_set_style_text_color(ui.footer_uptime, COL_FREE, 0);
    lv_obj_set_style_text_font(ui.footer_uptime, &lv_font_montserrat_14, 0);
    lv_obj_align(ui.footer_uptime, LV_ALIGN_RIGHT_MID, 0, 0);

    refresh_ui(true);
    sync_board_leds(room_board_leds());
    (void)lv_timer_create(last_look_tick_cb, 50, NULL);
}
