/*
 * T110 graphical installer, written for this project.
 * Static 32-bit ARM ELF, no libc, raw syscalls only.
 * Installed in the ZIP as
 * META-INF/com/google/android/update-binary.
 *
 * Why not the AROMA-Next engine any more: builds 1 to 10
 * shipped the official ANI engine and tried to fix the
 * wizard orientation through its persisted touch_rot
 * config (270, then 90, then forced into every config
 * location). Real-hardware tests kept reporting the
 * wizard inverted and the tablet looping into Download
 * mode. Reading the ANI sources showed the rotation is
 * applied late (settings load after the background
 * canvases are allocated at the unrotated size) and raw
 * portrait touch is scaled to the landscape framebuffer
 * before the rotation transform, transposing the axes on
 * this panel. Rather than flip the config again, build 11
 * replaces the engine with this small installer, written
 * for goyawifi only:
 *
 *   - Logical portrait canvas 600x1024, drawn rotated
 *     into the 1024x600 framebuffer by our own blit.
 *   - First screen is an orientation check: Volume+
 *     flips the picture 180 degrees, Power confirms.
 *     Whichever way the panel actually sits, the user
 *     makes it upright once, and touch mapping follows
 *     the same flip. No persisted config anywhere.
 *   - Touch from evdev, scaled from the sensor's own
 *     ABS ranges; Volume keys + Power/Home always work.
 *   - Choices land in /tmp/aroma prop files exactly as the
 *     updater-script and t110-aroma-apply.sh expect.
 *     The Wi-Fi password is only in wifi.prop in /tmp
 *     and then /data/adb/t110-wifi.conf mode 0600; it is
 *     never printed (masked on screen, SSID only in the
 *     review) and never in the repository or logs.
 *   - Install runs the real ROM update-binary
 *     (update-binary-installer, extracted from this ZIP)
 *     as a child, parses its ui_print/progress pipe and
 *     draws log + progress bar.
 *   - After a successful install the tablet reboots
 *     normally to the system by itself (15 s countdown,
 *     Power or Volume- for immediate). A normal reboot
 *     clears the sticky PMIC recovery flag that loops
 *     this tablet into Download mode; powering off does
 *     not. The same applies if the user cancels before
 *     flashing. On install failure nothing reboots
 *     automatically: the error stays on screen.
 *   - Build 13: on safe screens where no partition write
 *     is in progress (orientation check, wipe
 *     confirmation, review, countdown and failure
 *     screens), Volume- immediately issues the same
 *     normal reboot to system, never recovery/download.
 *     Other choice and keyboard screens keep Volume-
 *     as downward navigation.
 *   - Build 14: that reboot is explicit. The wizard uses
 *     LINUX_REBOOT_CMD_RESTART2 with the kernel command
 *     string "recovery_done", which the 88PM822 reboot
 *     notifier maps directly to
 *     PM822_BOOT_BY_RECOVERY_DONE (0x0c), instead of
 *     relying on a null command taking the same default.
 *     RB_AUTOBOOT remains as a fallback and a failed
 *     syscall is reported with its errno.
 *   - Build 15: TWRP owns the display when the ZIP is
 *     installed from TWRP. Real-hardware test of build 13
 *     stopped after the "Framebuffer" log line with the
 *     TWRP console still visible: the wizard drew into
 *     framebuffer page 0 while TWRP displayed another
 *     page (double buffering, yoffset), and then waited
 *     forever for input on an invisible screen. The
 *     wizard now logs every framebuffer step, unblanks,
 *     draws into every virtual page, pans the display
 *     back to page 0, and never waits silently: no input
 *     device, a failed framebuffer step, or 30 seconds
 *     without an answer on the orientation screen falls
 *     back to the text installer with the documented
 *     defaults (full install, wipe data keeping internal
 *     storage, Wi-Fi skipped), announced on screen.
 *   - Build 16: real-hardware test of build 15 stopped
 *     right after the "Orientation confirmed" log line.
 *     Probable cause: reporting that line on the recovery
 *     output fd makes TWRP repaint its console over the
 *     language screen the wizard just drew, and TWRP
 *     also receives the same keys (Power toggles its
 *     screen blank), so the wizard waited invisibly on
 *     the language screen. The wizard now grabs every
 *     input device exclusively (EVIOCGRAB, released by
 *     the kernel when the process exits), drains pending
 *     input at screen transitions, redraws the current
 *     screen every 400 ms while waiting so a recovery
 *     repaint can never cover it for long, and logs a
 *     heartbeat to /tmp/t110-wizard.log while a screen
 *     waits. No screen waits silently or invisibly.
 *
 * Build: scripts/build-t110-wizard.sh.
 */

typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;

#define SYS_exit 1
#define SYS_fork 2
#define SYS_read 3
#define SYS_write 4
#define SYS_open 5
#define SYS_close 6
#define SYS_execve 11
#define SYS_unlink 10
#define SYS_chmod 15
#define SYS_lseek 19
#define SYS_mkdir 39
#define SYS_pipe 42
#define SYS_ioctl 54
#define SYS_dup2 63
#define SYS_wait4 114
#define SYS_sync 36
#define SYS_reboot 88
#define SYS_syslog 103
#define SYS_mmap2 192
#define SYS_nanosleep 162
#define SYS_select 142

#define O_RDONLY 0
#define O_RDWR 2
#define O_WRONLY_CREAT_TRUNC 01101
#define O_NONBLOCK 04000
#define SEEK_SET 0
#define SEEK_END 2

static int sys4(int nr, int a, int b, int c, int d)
{
    register int r0 __asm__("r0") = a;
    register int r1 __asm__("r1") = b;
    register int r2 __asm__("r2") = c;
    register int r3 __asm__("r3") = d;
    register int r7 __asm__("r7") = nr;
    __asm__ volatile("svc 0" : "+r"(r0)
                     : "r"(r1), "r"(r2), "r"(r3), "r"(r7)
                     : "memory");
    return r0;
}
static int sys6(int nr, int a, int b, int c, int d, int e, int f)
{
    register int r0 __asm__("r0") = a;
    register int r1 __asm__("r1") = b;
    register int r2 __asm__("r2") = c;
    register int r3 __asm__("r3") = d;
    register int r4 __asm__("r4") = e;
    register int r5 __asm__("r5") = f;
    register int r7 __asm__("r7") = nr;
    __asm__ volatile("svc 0" : "+r"(r0)
                     : "r"(r1), "r"(r2), "r"(r3), "r"(r4),
                       "r"(r5), "r"(r7)
                     : "memory");
    return r0;
}
static int sys3(int nr, int a, int b, int c)
{ return sys4(nr, a, b, c, 0); }

static int xopen(const char *p, int f, int m)
{ return sys3(SYS_open, (int)p, f, m); }
static int xread(int fd, void *b, int n)
{ return sys3(SYS_read, fd, (int)b, n); }
static int xwrite(int fd, const void *b, int n)
{ return sys3(SYS_write, fd, (int)b, n); }
static int xclose(int fd) { return sys3(SYS_close, fd, 0, 0); }
static int xlseek(int fd, int o, int w)
{ return sys3(SYS_lseek, fd, o, w); }
static void xexit(int c) { sys3(SYS_exit, c, 0, 0); }

static int slen(const char *s) { int n = 0; while (s[n]) n++; return n; }
static int seq(const char *a, const char *b, int n)
{ int i; for (i = 0; i < n; i++) if (a[i] != b[i]) return 0; return 1; }
static void scopy(char *d, const char *s)
{ while ((*d++ = *s++) != 0) { } }

void *memcpy(void *dst, const void *src, unsigned int n)
{ u8 *d = dst; const u8 *s = src; while (n--) *d++ = *s++; return dst; }
void *memset(void *dst, int v, unsigned int n)
{ u8 *d = dst; while (n--) *d++ = (u8)v; return dst; }
void __aeabi_memcpy(void *d, const void *s, unsigned int n)
{ memcpy(d, s, n); }
void __aeabi_memcpy4(void *d, const void *s, unsigned int n)
{ memcpy(d, s, n); }
void __aeabi_memcpy8(void *d, const void *s, unsigned int n)
{ memcpy(d, s, n); }
void __aeabi_memset(void *d, unsigned int n, int v)
{ memset(d, v, n); }
void __aeabi_memclr(void *d, unsigned int n) { memset(d, 0, n); }
void __aeabi_memclr4(void *d, unsigned int n) { memset(d, 0, n); }
void __aeabi_memclr8(void *d, unsigned int n) { memset(d, 0, n); }

/* Cortex-A9 has no hardware divide and there is no libc:
 * every variable division goes through this helper. */
static u32 udiv32(u32 a, u32 b)
{
    u32 q = 0, r = 0;
    int i;
    if (b == 0) return 0;
    for (i = 31; i >= 0; i--) {
        r = (r << 1) | ((a >> i) & 1u);
        if (r >= b) { r -= b; q |= (1u << i); }
    }
    return q;
}
static int idiv(int a, int b)
{
    if (b == 0) return 0;
    if (a < 0) return -(int)udiv32((u32)(-a), (u32)(b < 0 ? -b : b)) *
                      (b < 0 ? -1 : 1);
    return (int)udiv32((u32)a, (u32)(b < 0 ? -b : b)) * (b < 0 ? -1 : 1);
}

static u16 rd16(const u8 *p) { return (u16)(p[0] | (p[1] << 8)); }
static u32 rd32(const u8 *p)
{ return (u32)p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) |
         ((u32)p[3] << 24); }

static void write_all(int fd, const char *buf, int n)
{
    while (n > 0) {
        int w = xwrite(fd, buf, n);
        if (w <= 0) return;
        buf += w; n -= w;
    }
}
static int g_out_fd = -1;
/* Log to the tmp file only. Unlike report(), this does
 * not write ui_print on the recovery fd, so it cannot
 * make TWRP repaint its console over the wizard. */
static void log_file(const char *msg)
{
    int lfd = xopen("/tmp/t110-wizard.log", 0101 | 02000, 0644);
    if (lfd >= 0) {
        write_all(lfd, msg, slen(msg));
        write_all(lfd, "\n", 1);
        xclose(lfd);
    }
}
static void report(const char *msg)
{
    if (g_out_fd > 0) {
        write_all(g_out_fd, "ui_print ", 9);
        write_all(g_out_fd, msg, slen(msg));
        write_all(g_out_fd, "\nui_print\n", 10);
    }
    write_all(2, "t110-wizard: ", 13);
    write_all(2, msg, slen(msg));
    write_all(2, "\n", 1);
    log_file(msg);
}
static void sleep_ms(int ms)
{
    int ts[2];
    ts[0] = idiv(ms, 1000);
    ts[1] = (ms - ts[0] * 1000) * 1000000;
    sys3(SYS_nanosleep, (int)ts, 0, 0);
}

/* ---- framebuffer + logical portrait canvas ---- */

#define LW 600
#define LH 1024
static u32 canvas[LW * LH];
static u8 *fb_mem;
static int fb_w, fb_h, fb_stride, fb_bpp;
static int fb_roff, fb_rlen, fb_goff, fb_glen, fb_boff, fb_blen;
static int fb_fd = -1;
static int fb_yoffset, fb_yres_virtual;
static u32 fb_smem_len;
static u8 fb_var[160];
static int g_flip; /* 0: base rotation, 1: rotated 180 more */

#include "t110-font.h"

static void report_num(const char *label, int value)
{
    char buf[96];
    int n = 0;
    const char *p;
    for (p = label; *p && n < 80; p++) buf[n++] = *p;
    if (value < 0) { buf[n++] = '-'; value = -value; }
    char rev[12];
    int m = 0;
    if (value == 0) rev[m++] = '0';
    while (value > 0) {
        rev[m++] = (char)('0' + value % 10);
        value = idiv(value, 10);
    }
    while (m > 0) buf[n++] = rev[--m];
    buf[n] = 0;
    report(buf);
}

static int fb_open(void)
{
    static u8 fix[80];
    report("Framebuffer step 1: opening device.");
    int fd = xopen("/dev/graphics/fb0", O_RDWR | O_NONBLOCK, 0);
    if (fd < 0) {
        report_num("Framebuffer /dev/graphics/fb0 errno ",
                   -fd);
        fd = xopen("/dev/fb0", O_RDWR | O_NONBLOCK, 0);
    }
    if (fd < 0) {
        report_num("Framebuffer /dev/fb0 errno ", -fd);
        return -1;
    }
    fb_fd = fd;
    report("Framebuffer step 2: reading screen info.");
    if (sys3(SYS_ioctl, fd, 0x4600, (int)fb_var) < 0) {
        report("Framebuffer FBIOGET_VSCREENINFO failed.");
        return -1;
    }
    if (sys3(SYS_ioctl, fd, 0x4602, (int)fix) < 0) {
        report("Framebuffer FBIOGET_FSCREENINFO failed.");
        return -1;
    }
    fb_w = (int)rd32(fb_var + 0);
    fb_h = (int)rd32(fb_var + 4);
    fb_yres_virtual = (int)rd32(fb_var + 12);
    fb_yoffset = (int)rd32(fb_var + 20);
    fb_bpp = (int)rd32(fb_var + 24);
    fb_roff = (int)rd32(fb_var + 32); fb_rlen = (int)rd32(fb_var + 36);
    fb_goff = (int)rd32(fb_var + 44); fb_glen = (int)rd32(fb_var + 48);
    fb_boff = (int)rd32(fb_var + 56); fb_blen = (int)rd32(fb_var + 60);
    fb_stride = (int)rd32(fix + 44);
    fb_smem_len = rd32(fix + 20);
    report_num("Framebuffer width ", fb_w);
    report_num("Framebuffer height ", fb_h);
    report_num("Framebuffer virtual height ", fb_yres_virtual);
    report_num("Framebuffer displayed yoffset ", fb_yoffset);
    report_num("Framebuffer bits per pixel ", fb_bpp);
    report_num("Framebuffer stride ", fb_stride);
    if (fb_w <= 0 || fb_h <= 0 || fb_stride <= 0) return -1;
    if (fb_bpp != 16 && fb_bpp != 24 && fb_bpp != 32) return -1;
    if (fb_stride < fb_w * idiv(fb_bpp, 8)) return -1;
    int map_len = (int)fb_smem_len;
    if (map_len <= 0) map_len = fb_stride * fb_h;
    report("Framebuffer step 3: mapping memory.");
    int addr = sys6(SYS_mmap2, 0, map_len, 3 /*RW*/,
                    1 /*SHARED*/, fd, 0);
    if (addr < 0 && addr > -4096) {
        report_num("Framebuffer mmap errno ", -addr);
        return -1;
    }
    fb_mem = (u8 *)addr;
    /* TWRP may leave the panel blanked or displaying the
     * second double-buffer page. Unblank and pan back to
     * page 0; fb_flush also draws into every virtual page
     * so the picture is visible whichever page is shown. */
    int blank = sys3(SYS_ioctl, fd, 0x4611 /*FBIOBLANK*/,
                     0 /*FB_BLANK_UNBLANK*/);
    report_num("Framebuffer unblank result ", blank);
    fb_var[20] = fb_var[21] = fb_var[22] = fb_var[23] = 0;
    int pan = sys3(SYS_ioctl, fd, 0x4606 /*FBIOPAN_DISPLAY*/,
                   (int)fb_var);
    report_num("Framebuffer pan to page 0 result ", pan);
    report("Framebuffer ready.");
    return 0;
}

static u32 pack_pixel(u32 rgb)
{
    u32 r = (rgb >> 16) & 0xff, g = (rgb >> 8) & 0xff, b = rgb & 0xff;
    if (fb_rlen < 8) r >>= (8 - fb_rlen);
    if (fb_glen < 8) g >>= (8 - fb_glen);
    if (fb_blen < 8) b >>= (8 - fb_blen);
    return (r << fb_roff) | (g << fb_goff) | (b << fb_boff);
}

/* Logical (lx,ly) in 600x1024 portrait to framebuffer.
 * Base mapping for the 1024x600 panel rotates the canvas
 * 270 degrees clockwise into the framebuffer; g_flip adds
 * 180 degrees, chosen by the user on the first screen.
 * A portrait framebuffer is used directly. Anything else
 * is nearest-neighbour scaled. */
static void fb_flush(void)
{
    if (!fb_mem) return;
    int lx, ly;
    int bytes = idiv(fb_bpp, 8);
    for (ly = 0; ly < LH; ly++) {
        for (lx = 0; lx < LW; lx++) {
            int px, py;
            if (fb_w == 1024 && fb_h == 600) {
                if (!g_flip) { px = ly; py = 599 - lx; }
                else { px = 1023 - ly; py = lx; }
            } else if (fb_w == LW && fb_h == LH) {
                if (!g_flip) { px = lx; py = ly; }
                else { px = LW - 1 - lx; py = LH - 1 - ly; }
            } else {
                int sx = g_flip ? LW - 1 - lx : lx;
                int sy = g_flip ? LH - 1 - ly : ly;
                px = idiv(sx * fb_w, LW);
                py = idiv(sy * fb_h, LH);
            }
            if (px < 0 || px >= fb_w || py < 0 || py >= fb_h)
                continue;
            u32 v = pack_pixel(canvas[ly * LW + lx]);
            int page;
            int pages = fb_h > 0 && fb_yres_virtual > fb_h
                            ? idiv(fb_yres_virtual, fb_h) : 1;
            if (pages > 4) pages = 4;
            for (page = 0; page < pages; page++) {
                int off = (page * fb_h + py) * fb_stride +
                          px * bytes;
                if (fb_smem_len &&
                    (u32)(off + bytes) > fb_smem_len)
                    continue;
                u8 *dst = fb_mem + off;
                dst[0] = (u8)v;
                if (bytes > 1) dst[1] = (u8)(v >> 8);
                if (bytes > 2) dst[2] = (u8)(v >> 16);
                if (bytes > 3) dst[3] = (u8)(v >> 24);
            }
        }
    }
}

#define COL_BG     0x0b1026
#define COL_CARD   0x1a2140
#define COL_ACCENT 0x7c6cff
#define COL_TEXT   0xffffff
#define COL_DIM    0xb8c0e0
#define COL_SEL    0x2c3a7a
#define COL_OK     0x2ecc71
#define COL_ERR    0xe74c3c

static void fill_rect(int x, int y, int w, int h, u32 col)
{
    int i, j;
    for (j = y; j < y + h; j++) {
        if (j < 0 || j >= LH) continue;
        for (i = x; i < x + w; i++) {
            if (i < 0 || i >= LW) continue;
            canvas[j * LW + i] = col;
        }
    }
}
static void draw_char(int x, int y, char c, u32 col, int scale)
{
    if (c < 32 || c > 126) c = '?';
    const u8 *g = font_data[c - 32];
    int i, j, sx, sy;
    for (j = 0; j < FONT_H; j++) {
        for (i = 0; i < FONT_W; i++) {
            u8 byte = g[j * 2 + (i >> 3)];
            if (byte & (0x80 >> (i & 7))) {
                for (sy = 0; sy < scale; sy++)
                    for (sx = 0; sx < scale; sx++) {
                        int px = x + i * scale + sx;
                        int py = y + j * scale + sy;
                        if (px >= 0 && px < LW && py >= 0 && py < LH)
                            canvas[py * LW + px] = col;
                    }
            }
        }
    }
}
static int text_w(const char *s, int scale)
{ return slen(s) * FONT_W * scale; }
static void draw_text(int x, int y, const char *s, u32 col, int scale)
{
    while (*s) {
        draw_char(x, y, *s, col, scale);
        x += FONT_W * scale;
        s++;
    }
}
static void draw_text_center(int y, const char *s, u32 col, int scale)
{ draw_text(idiv(LW - text_w(s, scale), 2), y, s, col, scale); }

/* Word-wrapped body text; returns next y. */
static int draw_body(int x, int y, int maxw, const char *s, u32 col)
{
    int cx = x;
    while (*s) {
        if (*s == '\n') { cx = x; y += FONT_H + 6; s++; continue; }
        const char *w = s;
        int wl = 0;
        while (w[wl] && w[wl] != ' ' && w[wl] != '\n') wl++;
        if (cx > x && cx + wl * FONT_W > x + maxw) {
            cx = x; y += FONT_H + 6;
        }
        int i;
        for (i = 0; i < wl; i++) {
            draw_char(cx, y, s[i], col, 1);
            cx += FONT_W;
        }
        s += wl;
        if (*s == ' ') { cx += FONT_W; s++; }
    }
    return y + FONT_H + 6;
}

static void screen_header(const char *title)
{
    fill_rect(0, 0, LW, LH, COL_BG);
    fill_rect(0, 0, LW, 92, COL_CARD);
    draw_text_center(22, title, COL_TEXT, 2);
    fill_rect(0, 92, LW, 4, COL_ACCENT);
}
static void draw_button(int x, int y, int w, int h,
                        const char *label, int selected)
{
    fill_rect(x, y, w, h, selected ? COL_SEL : COL_CARD);
    if (selected) {
        fill_rect(x, y, w, 3, COL_ACCENT);
        fill_rect(x, y + h - 3, w, 3, COL_ACCENT);
        fill_rect(x, y, 3, h, COL_ACCENT);
        fill_rect(x + w - 3, y, 3, h, COL_ACCENT);
    }
    int tw = text_w(label, 1);
    if (tw > w - 16) tw = w - 16;
    draw_text(x + idiv(w - tw, 2), y + idiv(h - FONT_H, 2),
              label, COL_TEXT, 1);
}

/* ---- input: evdev keys + touch ---- */

#define KEY_VOLUP 115
#define KEY_VOLDOWN 114
#define KEY_POWER 116
#define KEY_HOME 102
#define EV_SYN 0
#define EV_KEY 1
#define EV_ABS 3
#define ABS_X 0
#define ABS_Y 1
#define ABS_MT_X 53
#define ABS_MT_Y 54
#define ABS_MT_TRACK 57
#define BTN_TOUCH 330

static int in_fds[16];
static int in_n;
static int touch_minx, touch_maxx, touch_miny, touch_maxy;
static int touch_raw_x = -1, touch_raw_y = -1, touch_down;

static int eviocgbit(int ev, int len)
{ return (int)(0x80000000u | ((u32)len << 16) | (0x45u << 8) |
               (u32)(0x20 + ev)); }
static int eviocgabs(int axis)
{ return (int)(0x80184540u + (u32)axis); }

static void input_open(void)
{
    int i;
    in_n = 0;
    touch_minx = 0; touch_maxx = 599;
    touch_miny = 0; touch_maxy = 1023;
    for (i = 0; i < 16; i++) {
        char path[24] = "/dev/input/event";
        int n = slen(path);
        if (i >= 10) path[n++] = (char)('0' + idiv(i, 10));
        path[n++] = (char)('0' + (i - idiv(i, 10) * 10));
        path[n] = 0;
        int fd = xopen(path, O_RDONLY | O_NONBLOCK, 0);
        if (fd < 0) continue;
        u8 bits[8];
        memset(bits, 0, sizeof(bits));
        int has_key = 0, has_abs = 0;
        if (sys3(SYS_ioctl, fd, eviocgbit(EV_KEY, 8),
                 (int)bits) >= 0)
            has_key = 1;
        memset(bits, 0, sizeof(bits));
        if (sys3(SYS_ioctl, fd, eviocgbit(EV_ABS, 8),
                 (int)bits) >= 0 &&
            (bits[ABS_MT_X >> 3] & (1 << (ABS_MT_X & 7))))
            has_abs = 1;
        if (!has_key && !has_abs) { xclose(fd); continue; }
        if (has_abs) {
            int absinfo[6];
            if (sys3(SYS_ioctl, fd, eviocgabs(ABS_MT_X),
                     (int)absinfo) >= 0 &&
                absinfo[2] > absinfo[1]) {
                touch_minx = absinfo[1];
                touch_maxx = absinfo[2];
            }
            if (sys3(SYS_ioctl, fd, eviocgabs(ABS_MT_Y),
                     (int)absinfo) >= 0 &&
                absinfo[2] > absinfo[1]) {
                touch_miny = absinfo[1];
                touch_maxy = absinfo[2];
            }
        }
        /* Exclusive grab: TWRP must not also receive the
         * keys (its Power handling blanks the panel) or
         * the touches while the wizard is on screen. The
         * kernel releases the grab when this process
         * exits, including the text-fallback path. */
        if (sys3(SYS_ioctl, fd, 0x40044590 /*EVIOCGRAB*/,
                 1) < 0)
            log_file("Input grab failed on one device.");
        in_fds[in_n++] = fd;
    }
}

/* Drop pending input at a screen transition so a key
 * release, a repeat, or the tail of a tap cannot act on
 * the next screen. */
static void drain_input(void)
{
    int i;
    u8 ev[16];
    for (i = 0; i < in_n; i++)
        while (xread(in_fds[i], ev, 16) == 16) { }
    touch_down = 0;
    touch_raw_x = -1;
    touch_raw_y = -1;
}

/* Raw sensor point to logical portrait point. The sensor
 * reports portrait 600x1024 on goyawifi; if a unit ever
 * reports landscape ranges, axes are swapped here. The
 * user-chosen flip is applied last, same as the blit. */
static void touch_to_logical(int rx, int ry, int *lx, int *ly)
{
    int range_x = touch_maxx - touch_minx;
    int range_y = touch_maxy - touch_miny;
    int x, y;
    if (range_x <= 0) range_x = 599;
    if (range_y <= 0) range_y = 1023;
    if (range_x > range_y) {
        x = idiv((ry - touch_miny) * (LW - 1), range_y);
        y = idiv((rx - touch_minx) * (LH - 1), range_x);
    } else {
        x = idiv((rx - touch_minx) * (LW - 1), range_x);
        y = idiv((ry - touch_miny) * (LH - 1), range_y);
    }
    if (x < 0) x = 0;
    if (x >= LW) x = LW - 1;
    if (y < 0) y = 0;
    if (y >= LH) y = LH - 1;
    if (g_flip) { x = LW - 1 - x; y = LH - 1 - y; }
    *lx = x; *ly = y;
}

#define ACT_NONE 0
#define ACT_UP 1
#define ACT_DOWN 2
#define ACT_OK 3
#define ACT_TAP 4
#define ACT_TIMEOUT 5

/* Wait for one action. Tap coordinates in logical space.
 * timeout_ms < 0 waits forever. */
static int wait_action(int timeout_ms, int *tap_x, int *tap_y)
{
    int waited = 0;
    for (;;) {
        /* select() over input fds, 100 ms slices. */
        u8 rfds[128];
        memset(rfds, 0, sizeof(rfds));
        int maxfd = -1, i;
        for (i = 0; i < in_n; i++) {
            int fd = in_fds[i];
            rfds[fd >> 3] |= (u8)(1 << (fd & 7));
            if (fd > maxfd) maxfd = fd;
        }
        int tv[2];
        tv[0] = 0; tv[1] = 100000;
        int r = sys6(SYS_select, maxfd + 1, (int)rfds, 0, 0,
                     (int)tv, 0);
        if (r <= 0) {
            if (r < 0) sleep_ms(10);
            waited += 100;
            if (timeout_ms >= 0 && waited >= timeout_ms)
                return ACT_TIMEOUT;
            continue;
        }
        for (i = 0; i < in_n; i++) {
            int fd = in_fds[i];
            if (!(rfds[fd >> 3] & (1 << (fd & 7)))) continue;
            u8 ev[16];
            while (xread(fd, ev, 16) == 16) {
                int type = rd16(ev + 8);
                int code = rd16(ev + 10);
                int value = (int)rd32(ev + 12);
                if (type == EV_KEY && value == 1) {
                    if (code == KEY_VOLUP) return ACT_UP;
                    if (code == KEY_VOLDOWN) return ACT_DOWN;
                    if (code == KEY_POWER || code == KEY_HOME)
                        return ACT_OK;
                    if (code == BTN_TOUCH) touch_down = 1;
                }
                if (type == EV_KEY && code == BTN_TOUCH &&
                    value == 0 && touch_down) {
                    touch_down = 0;
                    if (touch_raw_x >= 0) {
                        touch_to_logical(touch_raw_x,
                                         touch_raw_y,
                                         tap_x, tap_y);
                        return ACT_TAP;
                    }
                }
                if (type == EV_ABS) {
                    if (code == ABS_MT_X || code == ABS_X)
                        touch_raw_x = value;
                    if (code == ABS_MT_Y || code == ABS_Y)
                        touch_raw_y = value;
                    if (code == ABS_MT_TRACK) {
                        if (value >= 0) touch_down = 1;
                        else if (touch_down) {
                            touch_down = 0;
                            if (touch_raw_x >= 0) {
                                touch_to_logical(touch_raw_x,
                                                 touch_raw_y,
                                                 tap_x, tap_y);
                                return ACT_TAP;
                            }
                        }
                    }
                }
            }
        }
        /* Events arrived but none was an action (key
         * releases, touch moves, sensor noise): count
         * the time anyway so a timeout always fires,
         * and do not spin on an event flood. */
        sleep_ms(5);
        waited += 5;
        if (timeout_ms >= 0 && waited >= timeout_ms)
            return ACT_TIMEOUT;
    }
}

/* ---- ZIP extraction (stored entries only) ---- */

static u8 io_buf[16384];
static u8 tail_buf[70000];
static u8 cd_buf[65536];

static int extract_entry(const char *zip_path, const char *name,
                         const char *out_path)
{
    int zfd = xopen(zip_path, O_RDONLY, 0);
    if (zfd < 0) return -1;
    int size = xlseek(zfd, 0, SEEK_END);
    if (size < 22) { xclose(zfd); return -1; }
    int tail = size < (int)sizeof(tail_buf)
                   ? size : (int)sizeof(tail_buf);
    if (xlseek(zfd, size - tail, SEEK_SET) < 0) {
        xclose(zfd); return -1;
    }
    int got = 0;
    while (got < tail) {
        int n = xread(zfd, tail_buf + got, tail - got);
        if (n <= 0) break;
        got += n;
    }
    int eocd = -1, i;
    for (i = got - 22; i >= 0; i--) {
        if (tail_buf[i] == 'P' && tail_buf[i + 1] == 'K' &&
            tail_buf[i + 2] == 5 && tail_buf[i + 3] == 6) {
            eocd = i; break;
        }
    }
    if (eocd < 0) { xclose(zfd); return -1; }
    u32 cd_size = rd32(tail_buf + eocd + 12);
    u32 cd_off = rd32(tail_buf + eocd + 16);
    if (cd_size > sizeof(cd_buf)) { xclose(zfd); return -1; }
    if (xlseek(zfd, (int)cd_off, SEEK_SET) < 0) {
        xclose(zfd); return -1;
    }
    got = 0;
    while (got < (int)cd_size) {
        int n = xread(zfd, cd_buf + got, (int)cd_size - got);
        if (n <= 0) break;
        got += n;
    }
    if (got < (int)cd_size) { xclose(zfd); return -1; }
    int name_len = slen(name);
    u32 pos = 0;
    while (pos + 46 <= cd_size) {
        const u8 *cd = cd_buf + pos;
        if (!(cd[0] == 'P' && cd[1] == 'K' &&
              cd[2] == 1 && cd[3] == 2))
            break;
        u16 method = rd16(cd + 10);
        u32 comp_size = rd32(cd + 20);
        u16 fn_len = rd16(cd + 28);
        u16 extra_len = rd16(cd + 30);
        u16 comment_len = rd16(cd + 32);
        u32 local_off = rd32(cd + 42);
        if (fn_len == name_len &&
            seq((const char *)cd + 46, name, name_len)) {
            if (method != 0) { xclose(zfd); return -1; }
            u8 lh[30];
            if (xlseek(zfd, (int)local_off, SEEK_SET) < 0) {
                xclose(zfd); return -1;
            }
            if (xread(zfd, lh, 30) != 30 ||
                !(lh[0] == 'P' && lh[1] == 'K' &&
                  lh[2] == 3 && lh[3] == 4)) {
                xclose(zfd); return -1;
            }
            int data_off = (int)local_off + 30 +
                           rd16(lh + 26) + rd16(lh + 28);
            if (xlseek(zfd, data_off, SEEK_SET) < 0) {
                xclose(zfd); return -1;
            }
            int ofd = xopen(out_path, O_WRONLY_CREAT_TRUNC, 0755);
            if (ofd < 0) { xclose(zfd); return -1; }
            u32 left = comp_size;
            int ok = 1;
            while (left > 0) {
                int want = left < sizeof(io_buf)
                               ? (int)left : (int)sizeof(io_buf);
                int n = xread(zfd, io_buf, want);
                if (n <= 0) { ok = 0; break; }
                int done = 0;
                while (done < n) {
                    int w = xwrite(ofd, io_buf + done, n - done);
                    if (w <= 0) { ok = 0; break; }
                    done += w;
                }
                if (!ok) break;
                left -= (u32)n;
            }
            xclose(ofd);
            xclose(zfd);
            if (!ok) return -1;
            sys3(SYS_chmod, (int)out_path, 0755, 0);
            return 0;
        }
        pos += 46 + fn_len + extra_len + comment_len;
    }
    xclose(zfd);
    return -1;
}

static int run_child(const char *path, char **argv, char **envp)
{
    int pid = sys3(SYS_fork, 0, 0, 0);
    if (pid < 0) return 127;
    if (pid == 0) {
        sys3(SYS_execve, (int)path, (int)argv, (int)envp);
        xexit(127);
    }
    int status = 0;
    for (;;) {
        int r = sys4(SYS_wait4, pid, (int)&status, 0, 0);
        if (r == pid) break;
        if (r != -4) return 127;
    }
    if ((status & 0x7f) == 0) return (status >> 8) & 0xff;
    return 128 + (status & 0x7f);
}

/* ---- wizard state ---- */

static int g_fr = 1;
static int g_mode_full = 1;
static int g_wipe = 1;
static int g_wifi = 1;
static char g_ssid[33];
static char g_psk[64];

static const char *T(const char *fr, const char *en)
{ return g_fr ? fr : en; }

static void reboot_system(void);

/* Choice screen: returns chosen index, or -1 for Back.
 * Tap an option to choose it; Volume moves, Power
 * confirms; Back button at the bottom when allowed.
 * On the final pre-flash screens, Volume- is instead an
 * immediate normal reboot to system; Volume+ still
 * cycles through the options and touch still works. */
static int choice_screen(const char *title, const char *body,
                         const char **options, int n_opt,
                         int initial, int allow_back,
                         int volume_down_reboots)
{
    int sel = initial;
    int heart = 0;
    log_file(title);
    for (;;) {
        screen_header(title);
        int y = draw_body(36, 130, LW - 72, body, COL_DIM) + 18;
        int i;
        int opt_y[6];
        for (i = 0; i < n_opt; i++) {
            opt_y[i] = y;
            draw_button(36, y, LW - 72, 84, options[i], i == sel);
            y += 104;
        }
        if (allow_back)
            draw_button(36, LH - 120, 200, 76,
                        T("Retour", "Back"), 0);
        if (volume_down_reboots) {
            draw_text_center(LH - 72,
                             T("Vol haut: choix  Power: valider",
                               "Vol+: choose  Power: confirm"),
                             COL_DIM, 1);
            draw_text_center(LH - 36,
                             T("Vol bas: reboot systeme",
                               "Vol-: reboot to system"),
                             COL_DIM, 1);
        } else {
            draw_text_center(LH - 36,
                             T("Volume: choisir  Power: valider",
                               "Volume: choose  Power: confirm"),
                             COL_DIM, 1);
        }
        fb_flush();
        int tx = 0, ty = 0;
        /* 400 ms slices with a redraw each time: a TWRP
         * console repaint after a ui_print line can cover
         * this screen, the redraw wins it back. */
        int act = wait_action(400, &tx, &ty);
        if (act == ACT_TIMEOUT) {
            if (++heart >= 25) {
                heart = 0;
                log_file("Still waiting on choice screen.");
            }
            continue;
        }
        heart = 0;
        if (act == ACT_UP) sel = (sel + n_opt - 1) % n_opt;
        else if (act == ACT_DOWN && volume_down_reboots)
            reboot_system();
        else if (act == ACT_DOWN) sel = (sel + 1) % n_opt;
        else if (act == ACT_OK) { drain_input(); return sel; }
        else if (act == ACT_TAP) {
            for (i = 0; i < n_opt; i++)
                if (tx >= 36 && tx < LW - 36 &&
                    ty >= opt_y[i] && ty < opt_y[i] + 84) {
                    drain_input();
                    return i;
                }
            if (allow_back && tx >= 36 && tx < 236 &&
                ty >= LH - 120 && ty < LH - 44) {
                drain_input();
                return -1;
            }
        }
    }
}

/* On-screen keyboard. Returns 0 on OK, -1 on Back.
 * mask=1 shows stars instead of the typed text. */
static int keyboard_screen(const char *title, const char *body,
                           char *buf, int maxlen, int mask)
{
    static const char *rows_lower[4] = {
        "1234567890", "qwertyuiop", "asdfghjkl-", "zxcvbnm_."
    };
    static const char *rows_upper[4] = {
        "!@#$%^&*()", "QWERTYUIOP", "ASDFGHJKL+", "ZXCVBNM~,"
    };
    int upper = 0;
    int heart = 0;
    int focus = 0; /* 0..39 keys, 40 shift, 41 space, 42 del,
                      43 back, 44 ok */
    log_file(title);
    for (;;) {
        screen_header(title);
        int y = draw_body(36, 130, LW - 72, body, COL_DIM) + 10;
        fill_rect(36, y, LW - 72, 64, COL_CARD);
        char shown[66];
        int len = slen(buf);
        int i;
        for (i = 0; i < len && i < 32; i++)
            shown[i] = mask ? '*' : buf[i];
        shown[i] = 0;
        draw_text(52, y + 20, shown, COL_TEXT, 1);
        y += 92;
        const char **rows = upper ? rows_upper : rows_lower;
        int r, c;
        for (r = 0; r < 4; r++) {
            for (c = 0; c < 10; c++) {
                char label[2];
                label[0] = rows[r][c];
                label[1] = 0;
                int idx = r * 10 + c;
                draw_button(20 + c * 56, y + r * 76, 52, 68,
                            label, idx == focus);
            }
        }
        y += 4 * 76 + 12;
        draw_button(20, y, 104, 72, upper ? "abc" : "ABC",
                    focus == 40);
        draw_button(132, y, 200, 72, T("Espace", "Space"),
                    focus == 41);
        draw_button(340, y, 110, 72, "<-", focus == 42);
        draw_button(458, y, 122, 72, "OK", focus == 44);
        draw_button(36, LH - 120, 200, 76, T("Retour", "Back"),
                    focus == 43);
        draw_text_center(LH - 36,
                         T("Volume: bouger  Power: taper",
                           "Volume: move  Power: type"),
                         COL_DIM, 1);
        fb_flush();
        int tx = 0, ty = 0;
        int act = wait_action(400, &tx, &ty);
        if (act == ACT_TIMEOUT) {
            if (++heart >= 25) {
                heart = 0;
                log_file("Still waiting on keyboard screen.");
            }
            continue;
        }
        heart = 0;
        int pressed = -1;
        if (act == ACT_UP) focus = (focus + 44) % 45;
        else if (act == ACT_DOWN) focus = (focus + 1) % 45;
        else if (act == ACT_OK) pressed = focus;
        else if (act == ACT_TAP) {
            int ky = y - (4 * 76 + 12);
            for (r = 0; r < 4; r++)
                for (c = 0; c < 10; c++)
                    if (tx >= 20 + c * 56 && tx < 72 + c * 56 &&
                        ty >= ky + r * 76 && ty < ky + r * 76 + 68)
                        pressed = r * 10 + c;
            if (ty >= y && ty < y + 72) {
                if (tx >= 20 && tx < 124) pressed = 40;
                else if (tx >= 132 && tx < 332) pressed = 41;
                else if (tx >= 340 && tx < 450) pressed = 42;
                else if (tx >= 458 && tx < 580) pressed = 44;
            }
            if (tx >= 36 && tx < 236 &&
                ty >= LH - 120 && ty < LH - 44)
                pressed = 43;
            if (pressed >= 0) focus = pressed;
        }
        if (pressed < 0) continue;
        if (pressed < 40) {
            if (len < maxlen) {
                buf[len] = rows[idiv(pressed, 10)]
                               [pressed - idiv(pressed, 10) * 10];
                buf[len + 1] = 0;
            }
        } else if (pressed == 40) upper = !upper;
        else if (pressed == 41) {
            if (len < maxlen) { buf[len] = ' '; buf[len + 1] = 0; }
        } else if (pressed == 42) {
            if (len > 0) buf[len - 1] = 0;
        } else if (pressed == 43) { drain_input(); return -1; }
        else if (pressed == 44) { drain_input(); return 0; }
    }
}

/* ---- choices to /tmp/aroma prop files ---- */

static void write_prop(const char *name, const char *content)
{
    char path[64] = "/tmp/aroma/";
    int n = slen(path);
    scopy(path + n, name);
    int fd = xopen(path, O_WRONLY_CREAT_TRUNC, 0600);
    if (fd < 0) return;
    write_all(fd, content, slen(content));
    xclose(fd);
}

static void write_choices(void)
{
    sys3(SYS_mkdir, (int)"/tmp/aroma", 0755, 0);
    write_prop("lang.prop", g_fr ? "selected.0=1\n"
                                 : "selected.0=2\n");
    write_prop("install-mode.prop",
               g_mode_full ? "mode=full\n" : "mode=keep\n");
    write_prop("install-wipe.prop",
               g_wipe ? "wipe=wipe\n" : "wipe=keep\n");
    write_prop("install-extra.prop",
               g_wifi ? "wifi=1\n" : "wifi=0\n");
    char wifi[128];
    int n = 0;
    const char *p;
    for (p = "ssid="; *p; p++) wifi[n++] = *p;
    for (p = g_ssid; *p; p++) wifi[n++] = *p;
    wifi[n++] = '\n';
    for (p = "psk="; *p; p++) wifi[n++] = *p;
    for (p = g_psk; *p; p++) wifi[n++] = *p;
    wifi[n++] = '\n';
    wifi[n] = 0;
    write_prop("wifi.prop", wifi);
}

/* ---- install run with progress ---- */

static char log_lines[16][44];
static int log_n;
static int progress_pct;

static void log_push(const char *line)
{
    int i;
    if (log_n == 16) {
        for (i = 0; i < 15; i++) scopy(log_lines[i], log_lines[i + 1]);
        log_n = 15;
    }
    int n = slen(line);
    if (n > 42) n = 42;
    for (i = 0; i < n; i++) log_lines[log_n][i] = line[i];
    log_lines[log_n][n] = 0;
    log_n++;
}

static void draw_install(void)
{
    screen_header(T("Installation", "Installing"));
    draw_body(36, 130, LW - 72,
              T("Flash du systeme et du boot. Recovery "
                "conserve. Ne touchez a rien.",
                "Flashing system and boot. Recovery "
                "kept. Do not touch anything."),
              COL_DIM);
    fill_rect(36, 300, LW - 72, 36, COL_CARD);
    fill_rect(36, 300, idiv((LW - 72) * progress_pct, 100),
              36, COL_ACCENT);
    char pct[8];
    int n = 0;
    if (progress_pct >= 100) pct[n++] = '1';
    if (progress_pct >= 10)
        pct[n++] = (char)('0' + idiv(progress_pct, 10) % 10);
    pct[n++] = (char)('0' + progress_pct % 10);
    pct[n++] = '%';
    pct[n] = 0;
    draw_text_center(352, pct, COL_TEXT, 1);
    int i;
    for (i = 0; i < log_n; i++)
        draw_text(36, 420 + i * 34, log_lines[i], COL_DIM, 1);
    fb_flush();
}

static int parse_progress(const char *line)
{
    /* set_progress 0.500000 / show_progress 0.5 10 */
    const char *p = line;
    while (*p && !(*p >= '0' && *p <= '9')) p++;
    if (!*p) return -1;
    int whole = 0;
    while (*p >= '0' && *p <= '9') {
        whole = whole * 10 + (*p - '0');
        p++;
    }
    int frac = 0, digits = 0;
    if (*p == '.') {
        p++;
        while (*p >= '0' && *p <= '9' && digits < 2) {
            frac = frac * 10 + (*p - '0');
            digits++;
            p++;
        }
        while (digits < 2) { frac *= 10; digits++; }
    }
    int pct = whole * 100 + frac;
    if (pct < 0) pct = 0;
    if (pct > 100) pct = 100;
    return pct;
}

/* Run the real installer, drawing its output. Returns
 * its exit code. */
static int run_installer(const char *zip_path, char **envp,
                         const char *api_version)
{
    if (extract_entry(zip_path,
                      "META-INF/com/google/android/"
                      "update-binary-installer",
                      "/tmp/t110-installer") != 0)
        return 127;
    int fds[2];
    if (sys3(SYS_pipe, (int)fds, 0, 0) < 0) return 127;
    int pid = sys3(SYS_fork, 0, 0, 0);
    if (pid < 0) return 127;
    if (pid == 0) {
        xclose(fds[0]);
        char fdstr[8];
        int n = 0, v = fds[1];
        if (v >= 10) fdstr[n++] = (char)('0' + idiv(v, 10));
        fdstr[n++] = (char)('0' + v % 10);
        fdstr[n] = 0;
        char *argv[] = { "/tmp/t110-installer",
                         (char *)api_version, fdstr,
                         (char *)zip_path, 0 };
        sys3(SYS_execve, (int)argv[0], (int)argv, (int)envp);
        xexit(127);
    }
    xclose(fds[1]);
    log_n = 0;
    progress_pct = 0;
    draw_install();
    char line[256];
    int llen = 0;
    char chunk[512];
    for (;;) {
        int n = xread(fds[0], chunk, (int)sizeof(chunk));
        if (n <= 0) break;
        int i;
        for (i = 0; i < n; i++) {
            char c = chunk[i];
            if (c == '\n') {
                line[llen] = 0;
                if (seq(line, "ui_print ", 9)) {
                    if (line[9]) {
                        log_push(line + 9);
                        report(line + 9);
                    }
                } else if (seq(line, "set_progress", 12) ||
                           seq(line, "show_progress", 13)) {
                    int pct = parse_progress(line);
                    if (pct >= 0) progress_pct = pct;
                }
                llen = 0;
                draw_install();
            } else if (llen < 250) {
                line[llen++] = c;
            }
        }
    }
    xclose(fds[0]);
    int status = 0;
    for (;;) {
        int r = sys4(SYS_wait4, pid, (int)&status, 0, 0);
        if (r == pid) break;
        if (r != -4) return 127;
    }
    if ((status & 0x7f) == 0) return (status >> 8) & 0xff;
    return 128 + (status & 0x7f);
}

/* Pre-reboot diagnostics (build 19). If the tablet comes back into
 * recovery instead of the system, the next recovery session can read
 * /data/media/0/t110-reboot-diag.txt: the recovery command file that
 * could re-trigger recovery, and the kernel log tail, which holds the
 * "88pm822: reboot action=... cmd=... -> reg 0xef=0x.." line proving
 * what the PMIC was told. Best effort, never blocks the reboot. */
static char diag_buf[131072];

static void diag_write(int fd, const char *s)
{ xwrite(fd, s, slen(s)); }

static void save_diag(void)
{
    static const char *const paths[] = {
        "/data/media/0/t110-reboot-diag.txt",
        "/sdcard/t110-reboot-diag.txt", 0 };
    static char cmdbuf[512];
    int cn = 0;
    int cf = xopen("/cache/recovery/command", O_RDONLY, 0);
    if (cf >= 0) {
        cn = xread(cf, cmdbuf, (int)sizeof(cmdbuf) - 1);
        xclose(cf);
        if (cn < 0) cn = 0;
    }
    cmdbuf[cn] = 0;
    /* SYSLOG_ACTION_READ_ALL: returns the newest bytes that fit. */
    int kn = sys3(SYS_syslog, 3, (int)diag_buf,
                  (int)sizeof(diag_buf));
    if (kn < 0) kn = 0;
    for (int i = 0; paths[i]; i++) {
        int fd = xopen(paths[i], O_WRONLY_CREAT_TRUNC, 0644);
        if (fd < 0) continue;
        diag_write(fd, "=== /cache/recovery/command ");
        diag_write(fd, cf >= 0 ? "(present) ===\n" : "(absent) ===\n");
        diag_write(fd, cmdbuf);
        diag_write(fd, "\n=== kernel log tail ===\n");
        xwrite(fd, diag_buf, kn);
        xclose(fd);
        report(i == 0 ? "Diagnostics saved to t110-reboot-diag.txt"
                      : "Diagnostics saved to /sdcard");
        break;
    }
    /* A leftover recovery command would send the next boot straight
     * back into recovery: remove it (harmless if absent). */
    sys3(SYS_unlink, (int)"/cache/recovery/command", 0, 0);
    sys3(SYS_sync, 0, 0, 0);
}

/* Explicit recovery-done reboot: clears the sticky PMIC
 * recovery flag. LINUX_REBOOT_CMD_RESTART2 passes the
 * command string to kernel_restart(); the 88PM822 reboot
 * notifier maps "recovery_done" directly to
 * PM822_BOOT_BY_RECOVERY_DONE (0x0c) in register 0xef.
 * RB_AUTOBOOT (null command) takes the same notifier
 * default and remains as a fallback. */
static void reboot_system(void)
{
    report("Reboot to system with recovery_done "
           "(clears PMIC flag).");
    save_diag();
    sys3(SYS_sync, 0, 0, 0);
    int r = sys4(SYS_reboot, 0xfee1dead, 672274793,
                 0xa1b2c3d4, (int)"recovery_done");
    char buf[72] = "recovery_done reboot failed, errno ";
    int n = slen(buf);
    int e = r < 0 ? -r : r;
    char rev[12];
    int m = 0;
    if (e == 0) rev[m++] = '0';
    while (e > 0) {
        rev[m++] = (char)('0' + e % 10);
        e = idiv(e, 10);
    }
    while (m > 0) buf[n++] = rev[--m];
    buf[n] = 0;
    report(buf);
    sys3(SYS_sync, 0, 0, 0);
    sys4(SYS_reboot, 0xfee1dead, 672274793, 0x1234567, 0);
}

/* Countdown screen before auto-reboot. Power, Home,
 * touch or Volume- reboot to system immediately. */
static void countdown_reboot(const char *title,
                             const char *body)
{
    int secs;
    for (secs = 15; secs > 0; secs--) {
        screen_header(title);
        int y = draw_body(36, 160, LW - 72, body, COL_TEXT);
        char num[4];
        int n = 0;
        if (secs >= 10) num[n++] = (char)('0' + idiv(secs, 10));
        num[n++] = (char)('0' + secs % 10);
        num[n] = 0;
        draw_text_center(y + 40, num, COL_ACCENT, 3);
        draw_text_center(LH - 120,
                         T("Power: redemarrer maintenant",
                           "Power: reboot now"),
                         COL_DIM, 1);
        draw_text_center(LH - 80,
                         T("Vol bas: reboot systeme",
                           "Vol-: reboot to system"),
                         COL_DIM, 1);
        fb_flush();
        int tx = 0, ty = 0;
        int act = wait_action(1000, &tx, &ty);
        if (act == ACT_OK || act == ACT_TAP ||
            act == ACT_DOWN)
            break;
    }
    reboot_system();
    /* Reboot syscall failed: stay on screen with advice.
     * Volume- retries the normal system reboot; Power,
     * Home or touch returns to the recovery menu. */
    for (;;) {
        screen_header(title);
        draw_body(36, 160, LW - 72,
                  T("Redemarrage automatique impossible.\n\n"
                    "Vol bas: reboot systeme\n"
                    "Power: retour recovery",
                    "Automatic reboot failed.\n\n"
                    "Vol-: reboot to system\n"
                    "Power: back to recovery"),
                  COL_ERR);
        fb_flush();
        int tx = 0, ty = 0;
        int act = wait_action(400, &tx, &ty);
        if (act == ACT_DOWN) reboot_system();
        else if (act == ACT_OK || act == ACT_TAP) return;
    }
}


/* Text fallback: the user already confirmed the ZIP in
 * recovery, so a dead framebuffer must not strand the
 * install on an invisible screen. Defaults are the
 * recommended choices, announced on the recovery screen:
 * full install, wipe data keeping internal storage,
 * Wi-Fi skipped (join it in SetupWizard instead). */
static int text_fallback(const char *zip_path, char **argv,
                         char **envp, const char *reason)
{
    report(reason);
    report("Text installer fallback: full install, wipe "
           "data (internal storage kept), Wi-Fi skipped.");
    g_fr = 1;
    g_mode_full = 1;
    g_wipe = 1;
    g_wifi = 0;
    g_ssid[0] = 0;
    g_psk[0] = 0;
    write_choices();
    if (extract_entry(zip_path,
                      "META-INF/com/google/android/"
                      "update-binary-installer",
                      "/tmp/t110-installer") != 0) {
        report("Installer extraction failed, nothing flashed.");
        return 1;
    }
    char *iargv[] = { "/tmp/t110-installer", argv[1],
                      argv[2], argv[3], 0 };
    int code = run_child("/tmp/t110-installer", iargv, envp);
    int fd = xopen("/tmp/t110-install-ok", O_RDONLY, 0);
    if (code == 0 && fd >= 0) {
        xclose(fd);
        countdown_reboot(
            "Termine / Done",
            "Installation terminee. Redemarrage "
            "automatique vers le systeme.\n\n"
            "Installation complete. Automatic reboot "
            "to system.");
        return 0;
    }
    if (fd >= 0) xclose(fd);
    report("Text installer failed, nothing reboots by "
           "itself. Photo this screen.");
    return code ? code : 1;
}

/* ---- main flow ---- */

int wizard_main(int argc, char **argv)
{
    g_out_fd = argc >= 3 ? 0 : -1;
    if (argc >= 3) {
        int v = 0;
        const char *s = argv[2];
        while (*s >= '0' && *s <= '9') {
            v = v * 10 + (*s - '0');
            s++;
        }
        g_out_fd = v;
    }
    if (argc < 4) {
        report("Bad arguments from recovery.");
        return 1;
    }
    const char *zip_path = argv[3];
    char **envp = argv + argc + 1;
    sys3(SYS_unlink, (int)"/tmp/t110-install-ok", 0, 0);
    report("T110 graphical installer starting "
           "(home-made portrait wizard, build 16; "
           "Volume down reboots to system with "
           "recovery_done on safe screens).");

    if (fb_open() != 0)
        return text_fallback(zip_path, argv, envp,
                             "Framebuffer unavailable.");
    input_open();
    report_num("Input devices opened: ", in_n);
    if (in_n == 0)
        return text_fallback(zip_path, argv, envp,
                             "No input device available.");
    /* 1. Orientation check: flip until upright. The
     * screen redraws every 400 ms so a TWRP console
     * repaint cannot cover it; 30 seconds without an
     * answer falls back to the text installer. */
    report("Framebuffer first frame drawn, waiting for "
           "orientation answer (30 s, then text "
           "installer fallback).");
    {
        int waited_ms = 0;
        for (;;) {
            screen_header("T110 One UI 9.0");
            draw_text_center(200, "^", COL_ACCENT, 3);
            draw_body(36, 330, LW - 72,
                      "Si ce texte est a l'envers, appuyez sur "
                      "Volume haut pour retourner l'ecran.\n\n"
                      "If this text is upside down, press "
                      "Volume up to flip the screen.\n\n"
                      "Power / Home : OK, texte droit.\n\n"
                      "Vol bas: reboot systeme\n"
                      "Vol-: reboot to system",
                      COL_TEXT);
            draw_button(140, LH - 220, LW - 280, 92, "OK", 1);
            fb_flush();
            int tx = 0, ty = 0;
            int act = wait_action(400, &tx, &ty);
            if (act == ACT_TIMEOUT) {
                waited_ms += 400;
                if (waited_ms >= 30000)
                    return text_fallback(
                        zip_path, argv, envp,
                        "No orientation answer in 30 "
                        "seconds, screen may be "
                        "invisible under TWRP.");
                continue;
            }
            if (act == ACT_UP) g_flip = !g_flip;
            else if (act == ACT_DOWN) reboot_system();
            else if (act == ACT_OK) break;
            else if (act == ACT_TAP &&
                     tx >= 140 && tx < LW - 140 &&
                     ty >= LH - 220 && ty < LH - 128)
                break;
        }
    }
    drain_input();
    report(g_flip ? "Orientation confirmed (flipped), "
                    "language screen next."
                  : "Orientation confirmed (base), "
                    "language screen next.");

    /* 2. Language. */
    {
        const char *opts[2] = { "Francais", "English" };
        int c = choice_screen(
            "Langue / Language",
            "Choisissez la langue / Choose language :",
            opts, 2, 0, 0, 0);
        g_fr = (c == 0);
    }

    /* 3..6. Choices with back navigation. */
    int step = 0;
    while (step < 4) {
        if (step == 0) {
            const char *opts[2];
            opts[0] = T("Installation complete (recommande)",
                        "Full install (recommended)");
            opts[1] = T("Garder les donnees actuelles",
                        "Keep current data");
            int c = choice_screen(
                T("Mode d'installation", "Install mode"),
                T("Systeme et boot ; recovery installe "
                  "conserve.",
                  "System and boot; installed recovery kept."),
                opts, 2, g_mode_full ? 0 : 1, 0, 0);
            g_mode_full = (c == 0);
            step = 1;
        } else if (step == 1) {
            const char *opts[2];
            opts[0] = T("Effacer les donnees",
                        "Wipe data");
            opts[1] = T("Garder les donnees", "Keep data");
            int c = choice_screen(
                T("Donnees", "Data"),
                T("Effacer : applis et reglages effaces, "
                  "stockage interne garde.",
                  "Wipe: apps and settings erased, "
                  "internal storage kept."),
                opts, 2, g_wipe ? 0 : 1, 1, 0);
            if (c < 0) { step = 0; continue; }
            g_wipe = (c == 0);
            step = 2;
        } else if (step == 2) {
            const char *opts[2];
            opts[0] = T("Configurer le Wi-Fi maintenant",
                        "Configure Wi-Fi now");
            opts[1] = T("Passer le Wi-Fi", "Skip Wi-Fi");
            int c = choice_screen(
                "Wi-Fi",
                T("SSID et mot de passe pour le premier "
                  "boot et le debug Wi-Fi.",
                  "SSID and password for first boot and "
                  "Wi-Fi debug."),
                opts, 2, g_wifi ? 0 : 1, 1, 0);
            if (c < 0) { step = 1; continue; }
            g_wifi = (c == 0);
            step = 3;
        } else if (step == 3) {
            if (!g_wifi) { step = 4; break; }
            if (keyboard_screen(
                    T("Nom du reseau Wi-Fi (SSID)",
                      "Wi-Fi network name (SSID)"),
                    T("Tapez le SSID exact. Vide = passer.",
                      "Type the exact SSID. Empty = skip."),
                    g_ssid, 32, 0) < 0) {
                step = 2; continue;
            }
            if (g_ssid[0] &&
                keyboard_screen(
                    T("Mot de passe Wi-Fi", "Wi-Fi password"),
                    T("Il reste sur cette tablette, "
                      "supprime au premier boot. Vide = "
                      "reseau ouvert.",
                      "Stays on this tablet, deleted at "
                      "first boot. Empty = open network."),
                    g_psk, 63, 1) < 0) {
                continue;
            }
            step = 4;
        }
    }

    /* 7. Wipe confirmation + review. */
    if (g_wipe) {
        const char *opts[2];
        opts[0] = T("Oui, effacer et installer",
                    "Yes, wipe and install");
        opts[1] = T("Annuler", "Cancel");
        int c = choice_screen(
            T("Confirmer l'effacement", "Confirm data wipe"),
            T("Applis et reglages seront effaces. "
              "Stockage interne garde.",
              "Apps and settings will be erased. "
              "Internal storage kept."),
            opts, 2, 0, 0, 1);
        if (c == 1) {
            countdown_reboot(
                T("Annule", "Cancelled"),
                T("Rien n'a ete flashe. Redemarrage "
                  "automatique vers le systeme pour "
                  "effacer le flag PMIC.",
                  "Nothing was flashed. Automatic "
                  "reboot to system to clear the "
                  "PMIC flag."));
            return 1;
        }
    }
    {
        char body[320];
        int n = 0;
        const char *parts[8];
        parts[0] = T("Pret a installer.\n\nMode : ",
                     "Ready to install.\n\nMode: ");
        parts[1] = g_mode_full ? T("complete", "full")
                               : T("garder donnees", "keep data");
        parts[2] = T("\nDonnees : ", "\nData: ");
        parts[3] = g_wipe ? T("effacer", "wipe")
                          : T("garder", "keep");
        parts[4] = "\nWi-Fi SSID : ";
        parts[5] = g_ssid[0] ? g_ssid : "-";
        parts[6] = T("\n\nPremier boot : 10 a 15 minutes, "
                     "tablette branchee.",
                     "\n\nFirst boot: 10-15 minutes, "
                     "keep plugged in.");
        parts[7] = 0;
        int i;
        for (i = 0; parts[i]; i++) {
            const char *p = parts[i];
            while (*p && n < 310) body[n++] = *p++;
        }
        body[n] = 0;
        const char *opts[2];
        opts[0] = T("Installer maintenant", "Install now");
        opts[1] = T("Annuler", "Cancel");
        int c = choice_screen(T("Recapitulatif", "Review"),
                              body, opts, 2, 0, 0, 1);
        if (c == 1) {
            countdown_reboot(
                T("Annule", "Cancelled"),
                T("Rien n'a ete flashe. Redemarrage "
                  "automatique vers le systeme pour "
                  "effacer le flag PMIC.",
                  "Nothing was flashed. Automatic "
                  "reboot to system to clear the "
                  "PMIC flag."));
            return 1;
        }
    }

    /* 8. Install. */
    write_choices();
    int code = run_installer(zip_path, envp, argv[1]);
    int marker = xopen("/tmp/t110-install-ok", O_RDONLY, 0);
    if (code == 0 && marker >= 0) {
        xclose(marker);
        progress_pct = 100;
        draw_install();
        sleep_ms(800);
        countdown_reboot(
            T("Termine", "Done"),
            T("Installation terminee. Redemarrage "
              "automatique vers le systeme, il efface "
              "le flag PMIC. Ne touchez a rien, "
              "n'eteignez pas.",
              "Installation complete. Automatic "
              "reboot to system, it clears the PMIC "
              "flag. Do not touch anything, do not "
              "power off."));
        return 0;
    }
    if (marker >= 0) xclose(marker);
    for (;;) {
    screen_header(T("Echec", "Failed"));
    draw_body(36, 160, LW - 72,
              T("L'installation a echoue, rien ne "
                "redemarre tout seul. Photo de cet "
                "ecran.\n\n"
                "Vol bas: reboot systeme\n"
                "Power: retour recovery\n\n"
                "Jamais de redemarrage logiciel "
                "vers recovery ou download.",
                "Install failed, nothing reboots by "
                "itself. Photo this screen.\n\n"
                "Vol-: reboot to system\n"
                "Power: back to recovery\n\n"
                "Never software reboot to recovery "
                "or download."),
              COL_ERR);
    int i;
    for (i = 0; i < log_n; i++)
        draw_text(36, 520 + i * 34, log_lines[i], COL_DIM, 1);
    fb_flush();
    {
        int tx = 0, ty = 0;
        int act = wait_action(400, &tx, &ty);
        if (act == ACT_DOWN) reboot_system();
        else if (act == ACT_OK || act == ACT_TAP) break;
    }
    }
    return 1;
}

__attribute__((naked)) void _start(void)
{
    __asm__ volatile(
        "ldr r0, [sp]\n"
        "add r1, sp, #4\n"
        "bl wizard_main\n"
        "mov r7, #1\n"
        "svc 0\n");
}
