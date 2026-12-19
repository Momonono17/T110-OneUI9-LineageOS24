/*
 * T110 AROMA launcher: static 32-bit ARM ELF, no libc,
 * raw syscalls only. Installed in the ZIP as
 * META-INF/com/google/android/update-binary.
 *
 * Why an ELF and not a shell script: the first version
 * was a /system/bin/sh script extracting the engine with
 * unzip. Real-hardware test 2026-12-19: signature
 * verified (result 0), then "Error in
 * /sideload/package.zip (status 1)" with no wizard.
 * Inspection of the base recovery ramdisk showed why:
 * /system/bin/unzip is a symlink to ziptool, and ziptool
 * is not shipped in the ramdisk, so extraction failed
 * for both the engine and the fallback and the script
 * exited 1. This launcher needs no external tool: it
 * parses the ZIP central directory itself and extracts
 * the stored (uncompressed) engine entry.
 *
 * Jobs, in order:
 *   1. Delete every persisted .aroma-next.conf candidate
 *      the AROMA-Next engine loads (/sdcard,
 *      /data/media/0, /data/adb) and write a fresh
 *      touch_rot=90-only config to every one of them
 *      (build 9; writing only the first let a stale
 *      config win on real hardware). ANI has no
 *      aroma-config key for the initial rotation; its
 *      compiled-in default is the panel's native
 *      1024x600 landscape, sideways in portrait.
 *      Real-hardware test 2026-12-19 showed the wizard
 *      inverted at 270 degrees, so build 8 writes 90
 *      degrees to start it upright in logical 600x1024
 *      portrait, display and touch together.
 *   2. Extract update-binary-engine from this ZIP to
 *      /tmp/aroma-engine, chmod 0755, exec it with the
 *      exact arguments recovery passed (version, output
 *      fd, ZIP path; sideload and SD-card paths both
 *      arrive in argv[3]).
 *   3. If extraction or exec fails, extract and exec
 *      update-binary-installer (the text installer) so
 *      the flash can still proceed.
 *   4. Build 10: if the updater finished successfully
 *      (marker /tmp/t110-install-ok, written only at the
 *      very end of updater-script), reboot normally to
 *      system right away instead of returning to the
 *      recovery menu. A normal reboot (RB_AUTOBOOT, no
 *      command argument) makes the kernel write
 *      PM822_BOOT_BY_RECOVERY_DONE and clears the sticky
 *      PMIC recovery flag that loops this tablet into
 *      Download mode; powering off does not clear it.
 *      The updater also forks a 15-second delayed reboot
 *      (install/bin/t110-auto-reboot.sh) for the case
 *      where the wizard done screen is never dismissed.
 *   5. Otherwise report on the recovery output fd and
 *      exit 1.
 *
 * Real-hardware test 2026-12-19, first ELF version: no
 * wizard, no message, status 1 then a recovery-level
 * status 3. Cause, proven by disassembly: the C _start
 * read argc/argv through a register variable bound to
 * sp, and the compiler emitted no load at all, so
 * launcher_main was called with whatever r0/r1 held at
 * process entry (zero on Linux ARM) and returned 1
 * silently before any report. Neither this launcher
 * (returns 1) nor the engine (returns 0, 1, 2 or 77)
 * ever emits 3; that final code is recovery's own
 * aborted-install result. _start is now naked assembly
 * loading argc/argv from the initial stack, every
 * stage is reported on the recovery output fd, stderr
 * and /tmp/aroma-launcher.log, and the engine runs as
 * a waited child so its exit status is reported too.
 *
 * Build: scripts/build-aroma-launcher.sh
 * (arm-linux-androideabi-gcc -nostdlib -static).
 */

typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;

#define SYS_exit   1
#define SYS_fork   2
#define SYS_read   3
#define SYS_write  4
#define SYS_open   5
#define SYS_close  6
#define SYS_execve 11
#define SYS_unlink 10
#define SYS_chmod  15
#define SYS_lseek  19
#define SYS_mkdir  39
#define SYS_wait4  114
#define SYS_sync   36
#define SYS_reboot 88

#define O_RDONLY 0
#define O_WRONLY_CREAT_TRUNC 01101 /* O_WRONLY|O_CREAT|O_TRUNC */
#define SEEK_SET 0
#define SEEK_END 2

static int sys4(int nr, int a, int b, int c, int d)
{
    register int r0 __asm__("r0") = a;
    register int r1 __asm__("r1") = b;
    register int r2 __asm__("r2") = c;
    register int r3 __asm__("r3") = d;
    register int r7 __asm__("r7") = nr;
    __asm__ volatile("svc 0"
                     : "+r"(r0)
                     : "r"(r1), "r"(r2), "r"(r3), "r"(r7)
                     : "memory");
    return r0;
}

static int sys3(int nr, int a, int b, int c)
{
    register int r0 __asm__("r0") = a;
    register int r1 __asm__("r1") = b;
    register int r2 __asm__("r2") = c;
    register int r7 __asm__("r7") = nr;
    __asm__ volatile("svc 0"
                     : "+r"(r0)
                     : "r"(r1), "r"(r2), "r"(r7)
                     : "memory");
    return r0;
}

static int xopen(const char *path, int flags, int mode)
{ return sys3(SYS_open, (int)path, flags, mode); }
static int xread(int fd, void *buf, int n)
{ return sys3(SYS_read, fd, (int)buf, n); }
static int xwrite(int fd, const void *buf, int n)
{ return sys3(SYS_write, fd, (int)buf, n); }
static int xclose(int fd) { return sys3(SYS_close, fd, 0, 0); }
static int xlseek(int fd, int off, int whence)
{ return sys3(SYS_lseek, fd, off, whence); }
static int xchmod(const char *path, int mode)
{ return sys3(SYS_chmod, (int)path, mode, 0); }
static int xmkdir(const char *path, int mode)
{ return sys3(SYS_mkdir, (int)path, mode, 0); }
static int xexecve(const char *path, char **argv, char **envp)
{ return sys3(SYS_execve, (int)path, (int)argv, (int)envp); }
static void xexit(int code) { sys3(SYS_exit, code, 0, 0); }

static int slen(const char *s)
{
    int n = 0;
    while (s[n]) n++;
    return n;
}

static int seq(const char *a, const char *b, int n)
{
    int i;
    for (i = 0; i < n; i++)
        if (a[i] != b[i]) return 0;
    return 1;
}

/* Provided for compiler-generated calls. */
void *memcpy(void *dst, const void *src, unsigned int n)
{
    u8 *d = dst;
    const u8 *s = src;
    while (n--) *d++ = *s++;
    return dst;
}
void *memset(void *dst, int v, unsigned int n)
{
    u8 *d = dst;
    while (n--) *d++ = (u8)v;
    return dst;
}

static u16 rd16(const u8 *p)
{ return (u16)(p[0] | (p[1] << 8)); }
static u32 rd32(const u8 *p)
{
    return (u32)p[0] | ((u32)p[1] << 8) |
           ((u32)p[2] << 16) | ((u32)p[3] << 24);
}

/* ---- orientation config ---- */

static const char *conf_candidates[] = {
    "/sdcard/.aroma-next.conf",
    "/data/media/0/.aroma-next.conf",
    "/data/adb/.aroma-next.conf",
    0
};

static u8 conf_buf[64];

/*
 * Build 9: force the orientation, leave nothing stale.
 *
 * The previous launcher preserved other preferences and
 * wrote only the FIRST candidate it could open, then
 * returned. Real-hardware report after build 8: "AROMA
 * nothing changes", still inverted. Two ways that first
 * write can be invisible to the engine:
 *   - /sdcard in the LineageOS Recovery ramdisk is a plain
 *     ramdisk directory (mode 0777, not a mount). Writing
 *     there succeeds, the launcher returns, and a later
 *     mount over /sdcard (or the engine resolving the
 *     mounted internal storage) hides that file and
 *     exposes the old persisted config underneath, with
 *     the old touch_rot value. The engine loads the
 *     FIRST existing candidate, so one stale file wins.
 *   - A stale config saved by a previous engine run in
 *     /data/media/0 or /data/adb is never touched when
 *     the /sdcard write succeeds first.
 * So: unlink every candidate, then write a fresh
 * touch_rot=90-only config to EVERY candidate that
 * opens, verify each by reading it back, and report how
 * many locations were forced. No preference is preserved:
 * a stale theme/lang line is not worth a wrong rotation.
 * Returns the number of verified locations.
 */
static int write_orientation(void)
{
    static const char *parents[] = {
        "/sdcard", "/data/media", "/data/media/0",
        "/data/adb", 0
    };
    const char *line = "touch_rot=90\n";
    int line_len = slen(line);
    int forced = 0;
    int i;
    for (i = 0; parents[i]; i++)
        xmkdir(parents[i], 0755);
    for (i = 0; conf_candidates[i]; i++)
        sys3(SYS_unlink, (int)conf_candidates[i], 0, 0);
    for (i = 0; conf_candidates[i]; i++) {
        int fd = xopen(conf_candidates[i],
                       O_WRONLY_CREAT_TRUNC, 0644);
        if (fd < 0) continue;
        int done = 0;
        while (done < line_len) {
            int n = xwrite(fd, line + done, line_len - done);
            if (n <= 0) break;
            done += n;
        }
        xclose(fd);
        if (done != line_len) continue;
        fd = xopen(conf_candidates[i], O_RDONLY, 0);
        if (fd < 0) continue;
        int n = xread(fd, conf_buf, (int)sizeof(conf_buf));
        xclose(fd);
        if (n == line_len &&
            seq((const char *)conf_buf, line, line_len))
            forced++;
    }
    return forced;
}

/* ---- ZIP extraction (stored entries only) ---- */

static u8 io_buf[16384];
static u8 tail_buf[70000];
static u8 cd_buf[65536];

/*
 * Extract entry `name` from the ZIP at `zip_path` to
 * `out_path`. Returns 0 on success. Works on whole-file
 * signed ZIPs: the signature lives in the EOCD comment,
 * the central directory is intact.
 */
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
    /* Find End Of Central Directory, scanning backwards. */
    int eocd = -1;
    int i;
    for (i = got - 22; i >= 0; i--) {
        if (tail_buf[i] == 'P' && tail_buf[i + 1] == 'K' &&
            tail_buf[i + 2] == 5 && tail_buf[i + 3] == 6) {
            eocd = i;
            break;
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
            /* Local header: name/extra lengths may differ. */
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
            xchmod(out_path, 0755);
            return 0;
        }
        pos += 46 + fn_len + extra_len + comment_len;
    }
    xclose(zfd);
    return -1;
}

/* ---- main ---- */

static int atoi_small(const char *s)
{
    int v = 0;
    while (*s >= '0' && *s <= '9') {
        v = v * 10 + (*s - '0');
        s++;
    }
    return v;
}

static void write_all(int fd, const char *buf, int n)
{
    while (n > 0) {
        int w = xwrite(fd, buf, n);
        if (w <= 0) return;
        buf += w;
        n -= w;
    }
}

/* Visible everywhere: recovery UI pipe, stderr (recovery
 * log) and a plain log file. Never silent again. */
static void report(int fd, const char *msg)
{
    if (fd > 0) {
        write_all(fd, "ui_print ", 9);
        write_all(fd, msg, slen(msg));
        write_all(fd, "\nui_print\n", 10);
    }
    write_all(2, "t110-aroma-launcher: ", 21);
    write_all(2, msg, slen(msg));
    write_all(2, "\n", 1);
    int lfd = xopen("/tmp/aroma-launcher.log",
                    0101 /* O_WRONLY|O_CREAT */ | 02000 /* O_APPEND */,
                    0644);
    if (lfd >= 0) {
        write_all(lfd, msg, slen(msg));
        write_all(lfd, "\n", 1);
        xclose(lfd);
    }
}

static void report_status(int fd, const char *what, int code)
{
    char buf[96];
    int n = 0;
    const char *p;
    for (p = what; *p && n < 70; p++) buf[n++] = *p;
    for (p = " exited with status "; *p; p++) buf[n++] = *p;
    if (code >= 100) buf[n++] = (char)('0' + code / 100);
    if (code >= 10) buf[n++] = (char)('0' + (code / 10) % 10);
    buf[n++] = (char)('0' + code % 10);
    buf[n] = 0;
    report(fd, buf);
}

/* Run path as a waited child; return its exit code, or
 * 128+signal, or 127 if execve itself failed in the child.
 * The engine SIGSTOPs its ancestors (this launcher and
 * recovery) while the wizard runs and SIGCONTs them on
 * every exit path, crash handler included, so waiting
 * here is safe. */
static int run_child(const char *path, char **argv, char **envp)
{
    int pid = sys3(SYS_fork, 0, 0, 0);
    if (pid < 0) return 127;
    if (pid == 0) {
        xexecve(path, argv, envp);
        xexit(127);
    }
    int status = 0;
    for (;;) {
        int r = sys4(SYS_wait4, pid, (int)&status, 0, 0);
        if (r == pid) break;
        if (r != -4) return 127; /* not EINTR */
    }
    if ((status & 0x7f) == 0)
        return (status >> 8) & 0xff;
    return 128 + (status & 0x7f);
}

/* Build 10: success marker means the Edify script ran
 * to its last line. Reboot normally (no argument) so
 * the PMIC sticky recovery flag is cleared and the
 * tablet boots the system by itself. Returns only if
 * the reboot syscall itself fails. */
static void auto_reboot_if_installed(int out_fd)
{
    int fd = xopen("/tmp/t110-install-ok", O_RDONLY, 0);
    if (fd < 0) return;
    xclose(fd);
    report(out_fd, "Installation complete. Automatic "
                   "normal reboot to system now "
                   "(clears the PMIC recovery flag).");
    sys3(SYS_sync, 0, 0, 0);
    /* RB_AUTOBOOT: plain restart, empty reboot cmd. */
    sys4(SYS_reboot, 0xfee1dead, 672274793, 0x1234567, 0);
    report(out_fd, "Automatic reboot syscall failed; "
                   "choose Reboot system now manually.");
}

int launcher_main(int argc, char **argv)
{
    int out_fd = argc >= 3 ? atoi_small(argv[2]) : -1;
    if (argc < 4) {
        report(out_fd, "AROMA launcher: bad arguments from "
                       "recovery, cannot start.");
        return 1;
    }
    const char *zip_path = argv[3];
    char **envp = argv + argc + 1;

    sys3(SYS_unlink, (int)"/tmp/t110-install-ok", 0, 0);
    report(out_fd, "AROMA launcher starting (portrait fix, "
                   "engine extraction).");
    {
        int forced = write_orientation();
        char buf[96];
        const char *pre = "AROMA orientation touch_rot=90 "
                          "forced in ";
        const char *post = " config location(s), old "
                           "config deleted.";
        int n = 0;
        const char *p;
        for (p = pre; *p; p++) buf[n++] = *p;
        buf[n++] = (char)('0' + forced);
        for (p = post; *p; p++) buf[n++] = *p;
        buf[n] = 0;
        report(out_fd, buf);
    }

    if (extract_entry(zip_path,
                      "META-INF/com/google/android/"
                      "update-binary-engine",
                      "/tmp/aroma-engine") == 0) {
        char *engine_argv[] = {
            "/tmp/aroma-engine", argv[1], argv[2], argv[3], 0
        };
        int code = run_child("/tmp/aroma-engine", engine_argv,
                             envp);
        if (code != 127) {
            auto_reboot_if_installed(out_fd);
            if (code != 0)
                report_status(out_fd, "AROMA engine", code);
            return code;
        }
        report(out_fd, "AROMA engine failed to start, "
                       "falling back to text installer.");
    } else {
        report(out_fd, "AROMA engine extraction failed, "
                       "falling back to text installer.");
    }

    if (extract_entry(zip_path,
                      "META-INF/com/google/android/"
                      "update-binary-installer",
                      "/tmp/aroma-installer") == 0) {
        char *installer_argv[] = {
            "/tmp/aroma-installer", argv[1], argv[2], argv[3], 0
        };
        int code = run_child("/tmp/aroma-installer",
                             installer_argv, envp);
        auto_reboot_if_installed(out_fd);
        if (code != 0)
            report_status(out_fd, "Text installer", code);
        return code;
    }
    report(out_fd, "Installer extraction failed, "
                   "nothing was flashed.");
    return 1;
}

/* Naked assembly entry: load argc/argv from the initial
 * stack exactly as the kernel laid it out. The previous
 * C version read them through a register variable bound
 * to sp and the compiler emitted no load at all, so
 * launcher_main saw argc=0 and exited 1 silently. */
__attribute__((naked)) void _start(void)
{
    __asm__ volatile(
        "ldr r0, [sp]\n"
        "add r1, sp, #4\n"
        "bl launcher_main\n"
        "mov r7, #1\n"
        "svc 0\n");
}
