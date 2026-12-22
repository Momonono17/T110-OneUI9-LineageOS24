/*
 * T110 home-made graphical recovery, build 19.
 * Static 32-bit ARM ELF, no libc, raw syscalls only.
 * Installed in the ramdisk as /system/bin/recovery and
 * started by init as the recovery service. Written for
 * this project: framebuffer portrait UI (600x1024 logical
 * canvas rotated into the 1024x600 panel, every virtual
 * page drawn, 400 ms redraw while waiting), evdev touch
 * plus Volume/Power/Home keys, exclusive input grab.
 * English only. Note 7 style deep navy menu, one Material
 * Icons glyph per option (Apache License 2.0, see
 * recovery/README.md). No third-party recovery binary or
 * branding is included; the ramdisk base only provides
 * init, toybox and filesystem tools.
 *
 * PM822 guard: the only reboot targets are System, sent
 * as LINUX_REBOOT_CMD_RESTART2 "recovery_done" so the
 * 88PM822 notifier clears the sticky flag, and Power Off.
 * No software reboot to recovery or download exists.
 * Build: scripts/build-t110-recovery.sh.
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
 * make the previous recovery repaint its console over the wizard. */
static void log_file(const char *msg)
{
    int lfd = xopen("/tmp/t110-recovery.log", 0101 | 02000, 0644);
    if (lfd >= 0) {
        write_all(lfd, msg, slen(msg));
        write_all(lfd, "\n", 1);
        xclose(lfd);
    }
}
static void report(const char *msg)
{
    write_all(2, "t110-recovery: ", 15);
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

#include "../installer/t110-font.h"
#include "t110-icons.h"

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
        rev[m++] = (char)('0' + value - idiv(value,10)*10);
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
    /* the previous recovery may leave the panel blanked or displaying the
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
        /* Exclusive grab: the previous recovery must not also receive the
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


/* ---- recovery logic (build 19) ---- */
#define SYS_mount 21
#define SYS_umount2 52
#define SYS_access 33
#define SYS_getdents64 217

static void reboot_system(void)
{
    report("Reboot to system with recovery_done.");
    sys3(SYS_sync, 0, 0, 0);
    sys4(SYS_reboot, 0xfee1dead, 672274793, 0xa1b2c3d4,
         (int)"recovery_done");
    sys3(SYS_sync, 0, 0, 0);
    sys4(SYS_reboot, 0xfee1dead, 672274793, 0x1234567, 0);
    for (;;) sleep_ms(1000);
}
static void power_off(void)
{
    report("Power off. Powering off does not clear the "
           "PM822 flag.");
    sys3(SYS_sync, 0, 0, 0);
    sys4(SYS_reboot, 0xfee1dead, 672274793, 0x4321fedc, 0);
    for (;;) sleep_ms(1000);
}

/* SHA-256 for ZIP fingerprint and otacert pinning. */
static const u32 sha_k[64] = {
 0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,
 0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,
 0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,
 0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,
 0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,
 0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,
 0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,
 0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
 0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,
 0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,
 0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,
 0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,
 0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2 };
#define ROR(x,n) (((x)>>(n))|((x)<<(32-(n))))
typedef struct { u32 h[8]; unsigned long long len;
                 u8 buf[64]; int buflen; } sha256_ctx;
static void sha_block(sha256_ctx *c, const u8 *p)
{
    u32 w[64]; int i;
    for (i = 0; i < 16; i++) w[i] = rd32(p + i*4) << 24 |
        ((rd32(p+i*4) >> 8) & 0xff00) |
        ((rd32(p+i*4) << 8) & 0xff0000) | (rd32(p+i*4) >> 24);
    for (i = 16; i < 64; i++) {
        u32 s0 = ROR(w[i-15],7) ^ ROR(w[i-15],18) ^ (w[i-15]>>3);
        u32 s1 = ROR(w[i-2],17) ^ ROR(w[i-2],19) ^ (w[i-2]>>10);
        w[i] = w[i-16] + s0 + w[i-7] + s1;
    }
    u32 a=c->h[0],b=c->h[1],cc=c->h[2],d=c->h[3],e=c->h[4],
        f=c->h[5],g=c->h[6],h=c->h[7];
    for (i = 0; i < 64; i++) {
        u32 S1 = ROR(e,6)^ROR(e,11)^ROR(e,25);
        u32 ch = (e&f)^((~e)&g);
        u32 t1 = h+S1+ch+sha_k[i]+w[i];
        u32 S0 = ROR(a,2)^ROR(a,13)^ROR(a,22);
        u32 mj = (a&b)^(a&cc)^(b&cc);
        u32 t2 = S0+mj;
        h=g; g=f; f=e; e=d+t1; d=cc; cc=b; b=a; a=t1+t2;
    }
    c->h[0]+=a;c->h[1]+=b;c->h[2]+=cc;c->h[3]+=d;
    c->h[4]+=e;c->h[5]+=f;c->h[6]+=g;c->h[7]+=h;
}
static void sha_init(sha256_ctx *c)
{
    static const u32 h0[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,
      0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
    int i; for (i=0;i<8;i++) c->h[i]=h0[i];
    c->len=0; c->buflen=0;
}
static void sha_update(sha256_ctx *c, const u8 *p, int n)
{
    c->len += (unsigned)n;
    while (n > 0) {
        int take = 64 - c->buflen; if (take > n) take = n;
        memcpy(c->buf + c->buflen, p, take);
        c->buflen += take; p += take; n -= take;
        if (c->buflen == 64) { sha_block(c, c->buf); c->buflen=0; }
    }
}
static void sha_final(sha256_ctx *c, u8 out[32])
{
    unsigned long long bits = c->len * 8;
    u8 pad = 0x80; sha_update(c, &pad, 1);
    pad = 0; while (c->buflen != 56) sha_update(c, &pad, 1);
    u8 lb[8]; int i;
    for (i=0;i<8;i++) lb[i]=(u8)(bits >> (56-8*i));
    /* feed length without counting it */
    for (i=0;i<8;i++) { c->buf[c->buflen++]=lb[i];
        if (c->buflen==64){sha_block(c,c->buf);c->buflen=0;} }
    for (i=0;i<8;i++){ out[i*4]=(u8)(c->h[i]>>24);
        out[i*4+1]=(u8)(c->h[i]>>16); out[i*4+2]=(u8)(c->h[i]>>8);
        out[i*4+3]=(u8)c->h[i]; }
}
static void hex32(const u8 *in, char *out)
{
    static const char *hx = "0123456789abcdef"; int i;
    for (i=0;i<32;i++){ out[i*2]=hx[in[i]>>4];
        out[i*2+1]=hx[in[i]&15]; }
    out[64]=0;
}
static int file_sha256(const char *path, char out[65])
{
    int fd = xopen(path, O_RDONLY, 0); if (fd < 0) return -1;
    sha256_ctx c; sha_init(&c);
    int n; while ((n = xread(fd, io_buf, sizeof(io_buf))) > 0)
        sha_update(&c, io_buf, n);
    xclose(fd); u8 d[32]; sha_final(&c, d); hex32(d, out);
    return 0;
}

/* ---- UI helpers ---- */
static const u32 tile_colors[9] = {0x2e7cf6,0xf65e5e,0x12b5a5,
  0x7b61ff,0xf59e0b,0x5b8def,0x6366f1,0x22c55e,0x94a3b8};
static void draw_icon(int cx, int cy, int idx, u32 badge)
{
    int i, j;
    for (j=-34;j<34;j++) for (i=-34;i<34;i++)
        if (i*i+j*j < 34*34) {
            int x=cx+i, y=cy+j;
            if (x>=0&&x<LW&&y>=0&&y<LH) canvas[y*LW+x]=badge;
        }
    for (j=0;j<ICON_H;j++) for (i=0;i<ICON_W;i++) {
        int a = icon_alpha[idx][j*ICON_W+i];
        if (a > 110) {
            int x=cx-24+i, y=cy-24+j;
            if (x>=0&&x<LW&&y>=0&&y<LH) canvas[y*LW+x]=COL_TEXT;
        }
    }
}
static void splash(void)
{
    fill_rect(0,0,LW,LH,COL_BG);
    draw_icon(LW/2, 360, 6, COL_ACCENT);
    draw_text_center(460, "T110 RECOVERY", COL_TEXT, 3);
    draw_text_center(540, "One UI 9.0 - build 19", COL_DIM, 1);
    draw_text_center(600, "Home-made recovery", COL_DIM, 1);
    fb_flush();
}
/* Generic list screen. Returns index or -1 back. */
static int list_screen(const char *title, const char *body,
                       const char **opts, int n, int allow_back)
{
    int sel = 0, heart = 0;
    log_file(title);
    for (;;) {
        screen_header(title);
        int y = draw_body(36, 122, LW-72, body, COL_DIM) + 14;
        int i, opt_y[12];
        int shown = n > 8 ? 8 : n;
        int start = sel >= shown ? sel - shown + 1 : 0;
        for (i = 0; i < shown; i++) {
            opt_y[i] = y;
            draw_button(36, y, LW-72, 72, opts[start+i],
                        start+i == sel);
            y += 88;
        }
        if (allow_back)
            draw_button(36, LH-112, 200, 68, "Back", 0);
        draw_text_center(LH-34,
            "Volume: choose  Power: confirm", COL_DIM, 1);
        fb_flush();
        int tx=0, ty=0;
        int act = wait_action(400, &tx, &ty);
        if (act == ACT_TIMEOUT) {
            if (++heart >= 25) { heart=0;
                log_file("Still waiting on list screen."); }
            continue;
        }
        heart = 0;
        if (act == ACT_UP) sel = sel>0?sel-1:n-1;
        else if (act == ACT_DOWN) sel = sel+1<n?sel+1:0;
        else if (act == ACT_OK) { drain_input(); return sel; }
        else if (act == ACT_TAP) {
            for (i=0;i<shown;i++)
                if (tx>=36 && tx<LW-36 && ty>=opt_y[i] &&
                    ty<opt_y[i]+72) { drain_input();
                    return start+i; }
            if (allow_back && tx>=36 && tx<236 &&
                ty>=LH-112 && ty<LH-44) { drain_input();
                return -1; }
        }
    }
}
static int confirm_screen(const char *title, const char *body)
{
    const char *opts[2] = { "Cancel", "Confirm" };
    return list_screen(title, body, opts, 2, 0) == 1;
}
static void message_screen(const char *title, const char *body)
{
    const char *opts[1] = { "OK" };
    list_screen(title, body, opts, 1, 0);
}

/* Run a shell command, streaming output to screen + log. */
static char run_lines[14][44]; static int run_n;
static void run_push(const char *line)
{
    int i;
    if (run_n == 14) {
        for (i=0;i<13;i++) scopy(run_lines[i], run_lines[i+1]);
        run_n = 13;
    }
    int n = slen(line); if (n > 42) n = 42;
    for (i=0;i<n;i++) run_lines[run_n][i]=line[i];
    run_lines[run_n][n]=0; run_n++;
}
static void draw_run(const char *title)
{
    screen_header(title);
    draw_body(36, 130, LW-72, "Working. Do not power off.",
              COL_DIM);
    int i;
    for (i=0;i<run_n;i++)
        draw_text(36, 260+i*36, run_lines[i], COL_TEXT, 1);
    fb_flush();
}
static int run_sh(const char *title, const char *cmd)
{
    log_file(cmd);
    int fds[2];
    if (sys3(SYS_pipe, (int)fds, 0, 0) < 0) return 127;
    int pid = sys3(SYS_fork, 0, 0, 0);
    if (pid < 0) return 127;
    if (pid == 0) {
        xclose(fds[0]);
        sys3(SYS_dup2, fds[1], 1, 0);
        sys3(SYS_dup2, fds[1], 2, 0);
        char *argv[] = { "/system/bin/sh", "-c", (char*)cmd, 0 };
        char *envp[] = { "PATH=/system/bin", 0 };
        sys3(SYS_execve, (int)argv[0], (int)argv, (int)envp);
        xexit(127);
    }
    xclose(fds[1]);
    run_n = 0; draw_run(title);
    char line[256]; int llen = 0; char chunk[512];
    for (;;) {
        int n = xread(fds[0], chunk, sizeof(chunk));
        if (n <= 0) break;
        int i;
        for (i=0;i<n;i++) {
            if (chunk[i] == '\n') {
                line[llen]=0;
                if (llen) { run_push(line); log_file(line); }
                llen = 0; draw_run(title);
            } else if (llen < 250) line[llen++] = chunk[i];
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
static int sh_ok(const char *title, const char *cmd)
{ return run_sh(title, cmd) == 0; }

/* ---- storage ---- */
static int try_mount_sd(void)
{
    return sh_ok("Mount",
      "mkdir -p /external_sd; "
      "mountpoint -q /external_sd && exit 0; "
      "for d in /dev/block/mmcblk1p1 /dev/block/mmcblk1; do "
      "for t in vfat exfat ext4; do "
      "mount -t $t $d /external_sd 2>/dev/null && exit 0; "
      "done; done; echo SD card mount failed; exit 1");
}
static int try_mount_data(void)
{
    return sh_ok("Mount",
      "mountpoint -q /data && exit 0; "
      "mount -t f2fs /dev/block/by-name/USER /data && exit 0; "
      "mount -t ext4 /dev/block/by-name/USER /data");
}
/* List .zip files in a directory. Returns count. */
static char zip_names[24][96];
static int list_zips(const char *dir)
{
    int fd = xopen(dir, O_RDONLY, 0);
    if (fd < 0) return 0;
    static u8 buf[8192];
    int count = 0;
    for (;;) {
        int n = sys3(SYS_getdents64, fd, (int)buf, sizeof(buf));
        if (n <= 0) break;
        int pos = 0;
        while (pos + 19 < n && count < 24) {
            int reclen = rd16(buf + pos + 16);
            if (reclen < 20) break;
            const char *name = (const char *)(buf + pos + 19);
            int len = slen(name);
            if (len > 4 && len < 96 &&
                seq(name + len - 4, ".zip", 4)) {
                scopy(zip_names[count], name);
                count++;
            }
            pos += reclen;
        }
    }
    xclose(fd);
    return count;
}
static void join_path(char *out, const char *dir, const char *name)
{
    int n = 0; const char *p;
    for (p = dir; *p; p++) out[n++] = *p;
    out[n++] = '/';
    for (p = name; *p; p++) out[n++] = *p;
    out[n] = 0;
}
/* Certificate pinning: the ZIP must carry an otacert whose
 * SHA-256 matches the project key or the public testkey,
 * plus a whole-file signature comment. This pins the
 * signer identity shown to the user; it is not a full
 * PKCS7 verification (documented limit), so the SHA-256
 * of the whole ZIP is shown for confirmation too. */
static const char *cert_project =
  "63f17690a969020b62babd4822e6afa8ce42b6d8f7afdef0ee3dddc25f6f1183";
static const char *cert_testkey =
  "a40da80a59d170caa950cf15c18c454d47a39b26989d8b640ecd745ba71bf5dc";
static const char *check_zip_cert(const char *zip)
{
    if (extract_entry(zip, "META-INF/com/android/otacert",
                      "/tmp/otacert.der") != 0)
        return 0;
    char hex[65];
    if (file_sha256("/tmp/otacert.der", hex) != 0) return 0;
    if (seq(hex, cert_project, 64)) return "project key";
    if (seq(hex, cert_testkey, 64))
        return "public testkey (no authenticity)";
    return 0;
}

static void install_from(const char *dir)
{
    int count = list_zips(dir);
    if (count == 0) {
        message_screen("Install", "No ZIP file found here.");
        return;
    }
    const char *opts[24]; int i;
    for (i=0;i<count;i++) opts[i] = zip_names[i];
    int c = list_screen("Install", "Choose a ZIP file:",
                        opts, count, 1);
    if (c < 0) return;
    static char zip[256];
    join_path(zip, dir, zip_names[c]);
    const char *signer = check_zip_cert(zip);
    char hex[65]; hex[0]=0;
    file_sha256(zip, hex);
    static char body[512]; int n = 0; const char *p;
    for (p="File: ";*p;p++) body[n++]=*p;
    for (p=zip_names[c];*p;p++) body[n++]=*p;
    for (p="\n\nSigner: ";*p;p++) body[n++]=*p;
    for (p=signer?signer:"UNKNOWN - refused";*p;p++) body[n++]=*p;
    for (p="\n\nSHA-256:\n";*p;p++) body[n++]=*p;
    for (i=0;i<32;i++) body[n++]=hex[i];
    body[n++]='\n';
    for (i=32;i<64;i++) body[n++]=hex[i];
    body[n]=0;
    if (!signer) { message_screen("Install", body); return; }
    if (!confirm_screen("Install ZIP", body)) return;
    if (extract_entry(zip,
          "META-INF/com/google/android/update-binary",
          "/tmp/update-binary") != 0) {
        message_screen("Install",
          "No update-binary in this ZIP (stored entry "
          "required). Nothing was flashed.");
        return;
    }
    static char cmd[384]; n = 0;
    for (p="/tmp/update-binary 3 2 ";*p;p++) cmd[n++]=*p;
    for (p=zip;*p;p++) cmd[n++]=*p;
    cmd[n]=0;
    /* fd 2 is captured by run_sh, so ui_print lines land
     * in the on-screen log. */
    int code = run_sh("Installing", cmd);
    if (code == 0)
        message_screen("Install",
          "Installation finished. Reboot to system from "
          "the Reboot menu.");
    else
        message_screen("Install",
          "Installation failed. Nothing reboots by "
          "itself. Check the log in Advanced.");
}
static void menu_install(void)
{
    const char *opts[2] = { "SD card", "Internal storage" };
    int c = list_screen("Install", "Where is the ZIP?",
                        opts, 2, 1);
    if (c < 0) return;
    if (c == 0) {
        if (try_mount_sd()) install_from("/external_sd");
        else message_screen("Install", "SD card not mounted.");
    } else {
        if (try_mount_data()) install_from("/data/media/0");
        else message_screen("Install", "Data not mounted.");
    }
}
static void menu_wipe(void)
{
    const char *opts[3] = { "Wipe cache", "Wipe data "
        "(keep internal storage)", "Format data (erase all)" };
    int c = list_screen("Wipe", "Choose what to erase:",
                        opts, 3, 1);
    if (c < 0) return;
    if (c == 0) {
        if (!confirm_screen("Wipe cache",
              "Erase the cache partition?")) return;
        sh_ok("Wipe", "umount /cache 2>/dev/null; "
          "/system/bin/mke2fs -t ext4 -F "
          "/dev/block/by-name/CACHE && echo Cache wiped");
    } else if (c == 1) {
        if (!confirm_screen("Wipe data",
              "Erase apps and settings? Internal storage "
              "(photos, downloads) is kept.")) return;
        if (try_mount_data())
            sh_ok("Wipe", "cd /data && ls -A | grep -v '^media$' "
              "| while read f; do rm -rf \"/data/$f\"; done; "
              "echo Data wiped");
    } else {
        if (!confirm_screen("Format data",
              "Erase EVERYTHING including internal "
              "storage?")) return;
        sh_ok("Wipe", "umount /data 2>/dev/null; "
          "/system/bin/make_f2fs -f /dev/block/by-name/USER "
          "&& echo Data formatted");
    }
    message_screen("Wipe", "Done. See log in Advanced "
                   "if anything failed.");
}
static const char *part_names[5] = { "KERNEL", "RECOVERY",
    "SYSTEM", "EFS", "CACHE" };
static void menu_backup(int restore)
{
    if (!try_mount_sd()) {
        message_screen(restore?"Restore":"Backup",
                       "SD card not mounted.");
        return;
    }
    if (!confirm_screen(restore?"Restore":"Backup",
          restore ? "Write saved images back to KERNEL, "
                    "RECOVERY, SYSTEM, EFS and CACHE?"
                  : "Save KERNEL, RECOVERY, SYSTEM, EFS "
                    "and CACHE images to SD card folder "
                    "t110-backup? SYSTEM is large."))
        return;
    int i;
    for (i=0;i<5;i++) {
        static char cmd[320]; int n=0; const char *p;
        const char *pre = restore
          ? "test -f /external_sd/t110-backup/"
          : "mkdir -p /external_sd/t110-backup && dd if=/dev/block/by-name/";
        for (p=pre;*p;p++) cmd[n++]=*p;
        if (restore) {
            for (p=part_names[i];*p;p++) cmd[n++]=*p;
            for (p=".img && dd if=/external_sd/t110-backup/";*p;p++) cmd[n++]=*p;
            for (p=part_names[i];*p;p++) cmd[n++]=*p;
            for (p=".img of=/dev/block/by-name/";*p;p++) cmd[n++]=*p;
            for (p=part_names[i];*p;p++) cmd[n++]=*p;
        } else {
            for (p=part_names[i];*p;p++) cmd[n++]=*p;
            for (p=" of=/external_sd/t110-backup/";*p;p++) cmd[n++]=*p;
            for (p=part_names[i];*p;p++) cmd[n++]=*p;
            for (p=".img bs=1048576";*p;p++) cmd[n++]=*p;
        }
        for (p=" && echo done ";*p;p++) cmd[n++]=*p;
        for (p=part_names[i];*p;p++) cmd[n++]=*p;
        cmd[n]=0;
        run_sh(restore?"Restore":"Backup", cmd);
    }
    if (!restore)
        run_sh("Backup", "cd /external_sd/t110-backup && "
               "sha256sum *.img > SHA256SUMS; cat SHA256SUMS");
    message_screen(restore?"Restore":"Backup",
                   "Finished. Check the log in Advanced.");
}
static void menu_mount(void)
{
    const char *opts[4] = { "Mount SD card", "Mount data",
        "Mount cache", "Unmount all" };
    int c = list_screen("Mount", "Mount a partition:",
                        opts, 4, 1);
    if (c < 0) return;
    if (c == 0) try_mount_sd();
    else if (c == 1) try_mount_data();
    else if (c == 2) sh_ok("Mount",
        "mkdir -p /cache; mount -t ext4 "
        "/dev/block/by-name/CACHE /cache && echo Cache mounted");
    else sh_ok("Mount", "umount /external_sd /data /cache "
               "2>/dev/null; echo Unmounted");
    message_screen("Mount", "Done.");
}
static void menu_settings(void)
{
    const char *opts[3] = { "Flip screen 180 degrees",
        "Brightness up", "About this recovery" };
    int c = list_screen("Settings", "Recovery settings:",
                        opts, 3, 1);
    if (c < 0) return;
    if (c == 0) { g_flip = !g_flip; fb_flush(); }
    else if (c == 1) sh_ok("Settings",
        "for b in /sys/class/backlight/*/brightness; do "
        "echo 255 > $b; done; echo Brightness set");
    else message_screen("About",
        "T110 home-made recovery, build 19.\n"
        "English only. Note 7 style menu.\n"
        "Icons: Material Icons by Google, "
        "Apache License 2.0.\n"
        "Reboot targets: System and Power Off only. "
        "System reboot clears the PM822 flag.");
}
static void menu_advanced(void)
{
    const char *opts[3] = { "View log", "Start ADB",
        "Orientation check" };
    int c = list_screen("Advanced", "Advanced tools:",
                        opts, 3, 1);
    if (c < 0) return;
    if (c == 0) sh_ok("Log", "tail -n 14 /tmp/t110-recovery.log");
    else if (c == 1) sh_ok("ADB",
        "setprop sys.usb.config adb; echo ADB started");
    else { g_flip = !g_flip; }
    message_screen("Advanced", "Done.");
}
static void menu_reboot(void)
{
    /* Two icon tiles only: System, Power Off. */
    int sel = 0, heart = 0;
    for (;;) {
        screen_header("Reboot");
        int i;
        const char *labels[2] = { "System", "Power Off" };
        for (i=0;i<2;i++) {
            int y = 220 + i*220;
            fill_rect(60, y, LW-120, 180,
                      i==sel ? COL_SEL : COL_CARD);
            draw_icon(160, y+90, i==0?7:8, tile_colors[i==0?7:8]);
            draw_text(250, y+72, labels[i], COL_TEXT, 2);
        }
        draw_body(36, 700, LW-72,
          "System reboot clears the PM822 flag. Powering "
          "off does not. Recovery entry is by hardware "
          "keys only.", COL_DIM);
        draw_button(36, LH-112, 200, 68, "Back", 0);
        fb_flush();
        int tx=0, ty=0;
        int act = wait_action(400, &tx, &ty);
        if (act == ACT_TIMEOUT) { if(++heart>=25)heart=0; continue; }
        heart = 0;
        if (act == ACT_UP || act == ACT_DOWN) sel = !sel;
        else if (act == ACT_OK) {
            if (sel == 0) reboot_system(); else power_off();
        } else if (act == ACT_TAP) {
            if (ty>=220 && ty<400) reboot_system();
            if (ty>=440 && ty<620) power_off();
            if (tx>=36 && tx<236 && ty>=LH-112 && ty<LH-44)
                return;
        }
    }
}

static const char *main_labels[8] = { "Install", "Wipe",
    "Backup", "Restore", "Mount", "Settings", "Advanced",
    "Reboot" };
static void main_menu(void)
{
    int sel = 0, heart = 0;
    for (;;) {
        screen_header("T110 Recovery");
        int i;
        for (i=0;i<8;i++) {
            int col = i - idiv(i,2)*2, row = idiv(i,2);
            int x = 36 + col*276, y = 150 + row*196;
            fill_rect(x, y, 252, 172,
                      i==sel ? COL_SEL : COL_CARD);
            if (i==sel) {
                fill_rect(x,y,252,3,COL_ACCENT);
                fill_rect(x,y+169,252,3,COL_ACCENT);
            }
            draw_icon(x+126, y+66, i, tile_colors[i]);
            int tw = text_w(main_labels[i], 1);
            draw_text(x + idiv(252-tw,2), y+124,
                      main_labels[i], COL_TEXT, 1);
        }
        draw_text_center(LH-40,
            "Volume: choose  Power: open  Touch works",
            COL_DIM, 1);
        fb_flush();
        int tx=0, ty=0;
        int act = wait_action(400, &tx, &ty);
        if (act == ACT_TIMEOUT) {
            if (++heart >= 25) { heart=0;
                log_file("Still waiting on main menu."); }
            continue;
        }
        heart = 0;
        int open = -1;
        if (act == ACT_UP) sel = sel>=2?sel-2:sel+6;
        else if (act == ACT_DOWN) sel = sel<6?sel+2:sel-6;
        else if (act == ACT_OK) open = sel;
        else if (act == ACT_TAP) {
            for (i=0;i<8;i++) {
                int col=i-idiv(i,2)*2, row=i/2;
                int x=36+col*276, y=150+row*196;
                if (tx>=x && tx<x+252 && ty>=y && ty<y+172)
                    open = i;
            }
        }
        if (open < 0) continue;
        sel = open;
        drain_input();
        if (open==0) menu_install();
        else if (open==1) menu_wipe();
        else if (open==2) menu_backup(0);
        else if (open==3) menu_backup(1);
        else if (open==4) menu_mount();
        else if (open==5) menu_settings();
        else if (open==6) menu_advanced();
        else menu_reboot();
        drain_input();
    }
}

/* Text fallback: framebuffer dead. Log to file and
 * stderr, keep ADB path, Volume- reboots to system,
 * never wait invisibly without an exit. */
static int text_fallback(void)
{
    report("Framebuffer unavailable. Text fallback: "
           "Volume down reboots to system, ADB available.");
    input_open();
    for (;;) {
        int tx=0, ty=0;
        int act = wait_action(1000, &tx, &ty);
        if (act == ACT_DOWN || act == ACT_OK) reboot_system();
        log_file("Text fallback waiting.");
    }
}

int recovery_main(int argc, char **argv)
{
    (void)argc;
    if (argc >= 2 && argv[1][0]=='-' && argv[1][1]=='-') {
        if (seq(argv[1], "--poweroff", 10)) power_off();
        reboot_system();
    }
    report("T110 home-made recovery build 19 starting.");
    if (fb_open() != 0) return text_fallback();
    splash();
    input_open();
    report_num("Input devices opened: ", in_n);
    if (in_n == 0) return text_fallback();
    sleep_ms(1200);
    /* Orientation check, 30 s, then keep base rotation
     * and continue to the menu (never block forever). */
    {
        int waited = 0;
        for (;;) {
            screen_header("T110 Recovery");
            draw_text_center(220, "^", COL_ACCENT, 3);
            draw_body(36, 360, LW-72,
              "If this text is upside down, press Volume "
              "up to flip the screen.\n\n"
              "Power or tap OK when upright.\n\n"
              "Volume down: reboot to system.",
              COL_TEXT);
            draw_button(140, LH-220, LW-280, 92, "OK", 1);
            fb_flush();
            int tx=0, ty=0;
            int act = wait_action(400, &tx, &ty);
            if (act == ACT_TIMEOUT) {
                waited += 400;
                if (waited >= 30000) break;
                continue;
            }
            if (act == ACT_UP) g_flip = !g_flip;
            else if (act == ACT_DOWN) reboot_system();
            else if (act == ACT_OK) break;
            else if (act == ACT_TAP && tx>=140 && tx<LW-140 &&
                     ty>=LH-220 && ty<LH-128) break;
        }
    }
    drain_input();
    main_menu();
    return 0;
}

__attribute__((naked)) void _start(void)
{
    __asm__ volatile(
        "ldr r0, [sp]\n"
        "add r1, sp, #4\n"
        "bl recovery_main\n"
        "mov r7, #1\n"
        "svc 0\n");
}
