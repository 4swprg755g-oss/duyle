// FF iOS bypass - jailbreak/dylib/debug hide + report sniffer
// build: theos (rootful or rootless)
// target: com.dts.freefireth / com.dts.freefiremax (FF + FF MAX, all regions incl VN)

#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <objc/runtime.h>
#import <dlfcn.h>
#import <mach-o/dyld.h>
#import <mach/mach.h>
#import <mach/task.h>
#import <mach/task_info.h>
#import <mach/exception_types.h>
#import <dispatch/dispatch.h>
#import <stdarg.h>
#import <sys/stat.h>
#import <sys/proc.h>
#import <sys/sysctl.h>
#import <sys/types.h>
#import <sys/ptrace.h>
#import <unistd.h>
#import <errno.h>
#import <stdio.h>
#import <stdlib.h>
#import <string.h>
#import <spawn.h>

// ---------------------------------------------------------------- config
#define DBG 1
#define CLEAN_LOGS_ON_START 0   // 1 = truncate the log/db files in Documents at launch
#define BLOCK_REPORT_POST   0   // 1 = drop requests whose URL matches REPORT_HINTS (may break matchmaking)
#define HIDE_JAILBREAK      1

static const char *REPORT_HINTS[] = {
    "anogs", "anticheat", "anti-cheat", "report", "ban", "cheat", "gm/",
    "garena.com/gm", "secsdk", "tp2", NULL
};

static const char *JB_PATHS[] = {
    "/Applications/Cydia.app",
    "/Applications/Sileo.app",
    "/Applications/Zebra.app",
    "/Applications/Installer.app",
    "/Applications/blackra1n.app",
    "/Applications/FakeCarrier.app",
    "/Applications/Icy.app",
    "/Applications/IntelliScreen.app",
    "/Applications/SBSettings.app",
    "/Applications/WinterBoard.app",
    "/Library/MobileSubstrate",
    "/Library/MobileSubstrate/MobileSubstrate.dylib",
    "/Library/MobileSubstrate/DynamicLibraries",
    "/Library/Frameworks/CydiaSubstrate.framework",
    "/Library/Frameworks/CydiaSubstrate.framework/CydiaSubstrate",
    "/usr/lib/libsubstrate.dylib",
    "/usr/lib/libsubstitute.dylib",
    "/usr/lib/substitute-loader.dylib",
    "/usr/lib/libhooker.dylib",
    "/usr/lib/libellekit.dylib",
    "/usr/lib/TweakInject",
    "/usr/sbin/sshd",
    "/usr/bin/ssh",
    "/usr/bin/cycript",
    "/usr/bin/frida",
    "/usr/bin/frida-server",
    "/usr/bin/substrate",
    "/usr/bin/substitute",
    "/bin/bash",
    "/bin/sh",
    "/etc/apt",
    "/etc/apt/sources.list.d",
    "/private/etc/apt",
    "/private/var/lib/dpkg",
    "/var/lib/dpkg",
    "/var/jb",
    "/private/preboot",
    "/var/binpack",
    "/usr/libexec/cydia",
    "/usr/share/jailbreak",
    "/tmp/frida",
    "/var/tmp/frida",
    "/var/mobile/Library/Preferences/com.saurik.Cydia.plist",
    NULL
};

static const char *BAD_IMAGES[] = {
    "Substrate", "substrate", "Substitute", "substitute", "ElleKit", "ellekit",
    "libhooker", "TweakInject", "frida", "Frida", "cycript", "SSLKillSwitch",
    "ffbypass", "libffbypass", "zaka", "Cephei", "RockBootstrap",
    NULL
};

// ---------------------------------------------------------------- helpers
static inline int startsWith(const char *s, const char *p) {
    if (!s || !p) return 0;
    size_t n = strlen(p);
    return strncmp(s, p, n) == 0;
}

static BOOL isJBPath(const char *p) {
    if (!p) return NO;
    for (int i = 0; JB_PATHS[i]; i++)
        if (strcmp(p, JB_PATHS[i]) == 0) return YES;
    if (startsWith(p, "/var/jb/") || startsWith(p, "/private/preboot/")) return YES;
    if (startsWith(p, "/Applications/") && strstr(p, ".app")) {
        const char *bad[] = {"Cydia", "Sileo", "Zebra", "Installer", "Filza", NULL};
        for (int i = 0; bad[i]; i++) if (strstr(p, bad[i])) return YES;
    }
    if (strstr(p, "CydiaSubstrate") || strstr(p, "MobileSubstrate")) return YES;
    if (strstr(p, "libsubstitute") || strstr(p, "libellekit")) return YES;
    return NO;
}

static BOOL badImage(const char *n) {
    if (!n) return NO;
    for (int i = 0; BAD_IMAGES[i]; i++)
        if (strstr(n, BAD_IMAGES[i])) return YES;
    return NO;
}

static BOOL reportURL(NSString *u) {
    if (!u) return NO;
    NSString *l = u.lowercaseString;
    for (int i = 0; REPORT_HINTS[i]; i++)
        if ([l containsString:[NSString stringWithUTF8String:REPORT_HINTS[i]]]) return YES;
    return NO;
}

static void ffLog(NSString *fmt, ...) {
#if DBG
    va_list a; va_start(a, fmt);
    NSString *s = [[NSString alloc] initWithFormat:fmt arguments:a];
    va_end(a);
    NSLog(@"[ffbp] %@", s);
#endif
}

// ---------------------------------------------------------------- jailbreak path layer
#if HIDE_JAILBREAK

%hookf(int, access, const char *path, int mode) {
    if (isJBPath(path)) { errno = ENOENT; return -1; }
    return %orig;
}

%hookf(int, stat, const char *path, struct stat *buf) {
    if (isJBPath(path)) { errno = ENOENT; return -1; }
    return %orig;
}

%hookf(int, lstat, const char *path, struct stat *buf) {
    if (isJBPath(path)) { errno = ENOENT; return -1; }
    return %orig;
}

%hookf(FILE *, fopen, const char *path, const char *mode) {
    if (isJBPath(path)) { errno = ENOENT; return NULL; }
    return %orig;
}

%hookf(int, posix_spawn, pid_t *pid, const char *path, const posix_spawn_file_actions_t *fa,
       const posix_spawnattr_t *attr, char *const argv[], char *const envp[]) {
    if (isJBPath(path)) return ENOENT;
    return %orig;
}

%hookf(char *, getenv, const char *name) {
    if (name && (strcmp(name, "DYLD_INSERT_LIBRARIES") == 0)) return NULL;
    return %orig;
}

%hook NSFileManager
- (BOOL)fileExistsAtPath:(NSString *)path {
    if (isJBPath(path.UTF8String)) return NO;
    return %orig;
}
- (BOOL)fileExistsAtPath:(NSString *)path isDirectory:(BOOL *)isDir {
    if (isJBPath(path.UTF8String)) { if (isDir) *isDir = NO; return NO; }
    return %orig;
}
- (BOOL)isReadableFileAtPath:(NSString *)path {
    if (isJBPath(path.UTF8String)) return NO;
    return %orig;
}
- (BOOL)isWritableFileAtPath:(NSString *)path {
    if (isJBPath(path.UTF8String)) return NO;
    return %orig;
}
%end

%hook UIApplication
- (BOOL)canOpenURL:(NSURL *)url {
    NSString *s = url.absoluteString.lowercaseString;
    if (!s) return %orig;
    if ([s hasPrefix:@"cydia://"] || [s hasPrefix:@"sileo://"] ||
        [s hasPrefix:@"zbra://"] || [s hasPrefix:@"filza://"] ||
        [s hasPrefix:@"undecimus://"] || [s hasPrefix:@"santander://"]) return NO;
    return %orig;
}
%end

#endif // HIDE_JAILBREAK

// ---------------------------------------------------------------- dyld image layer
static char **gGood = NULL;
static uint32_t gGoodCount = 0;
static BOOL gBuilt = NO;

static void buildImageCache(void) {
    if (gBuilt) return;
    gBuilt = YES;
    uint32_t total = _dyld_image_count();
    gGood = (char **)calloc(total + 1, sizeof(char *));
    for (uint32_t i = 0; i < total; i++) {
        const char *n = _dyld_get_image_name(i);
        if (!n) continue;
        if (badImage(n)) continue;
        gGood[gGoodCount++] = strdup(n);
    }
}

%hookf(uint32_t, _dyld_image_count) {
    buildImageCache();
    return gGoodCount;
}

%hookf(const char *, _dyld_get_image_name, uint32_t idx) {
    buildImageCache();
    if (idx >= gGoodCount) return NULL;
    return gGood[idx];
}

%hookf(int, ptrace, int request, pid_t pid, caddr_t addr, int data) {
    if (request == PT_DENY_ATTACH) return 0;
    return %orig;
}

%hookf(int, sysctl, int *name, u_int namelen, void *oldp, size_t *oldlenp, void *newp, size_t newlen) {
    int r = %orig;
    if (r != 0 || !name || namelen < 3) return r;
    if (name[0] != CTL_KERN || name[1] != KERN_PROC) return r;

    if (name[2] == KERN_PROC_PID && namelen >= 4 && oldp && oldlenp) {
        if ((pid_t)name[3] == getpid() && *oldlenp >= sizeof(struct kinfo_proc)) {
            struct kinfo_proc *kp = (struct kinfo_proc *)oldp;
            kp->kp_proc.p_flag &= ~P_TRACED;
        }
    } else if (name[2] == KERN_PROC_ALL && oldp && oldlenp) {
        struct kinfo_proc *kp = (struct kinfo_proc *)oldp;
        size_t n = *oldlenp / sizeof(struct kinfo_proc);
        size_t w = 0;
        for (size_t i = 0; i < n; i++) {
            const char *nm = kp[i].kp_proc.p_comm;
            if (strstr(nm, "frida") || strstr(nm, "cycript") ||
                strstr(nm, "sshd") || strstr(nm, "substrate")) continue;
            if (w != i) kp[w] = kp[i];
            w++;
        }
        *oldlenp = w * sizeof(struct kinfo_proc);
    }
    return r;
}

%hookf(kern_return_t, task_get_exception_ports, task_t task, exception_mask_t mask,
       exception_mask_array_t masks, mach_msg_type_number_t *cnt,
       exception_handler_array_t handlers, exception_behavior_array_t behaviors,
       exception_flavor_array_t flavors) {
    if (task == mach_task_self()) return KERN_FAILURE;
    return %orig;
}

// ---------------------------------------------------------------- report sniffer / blocker
%hook NSURLSession
- (NSURLSessionDataTask *)dataTaskWithRequest:(NSURLRequest *)req
                            completionHandler:(void (^)(NSData *, NSURLResponse *, NSError *))h {
    NSURL *u = req.URL;
    if (reportURL(u.absoluteString)) {
        ffLog(@"report -> %@", u.absoluteString);
#if BLOCK_REPORT_POST
        return nil;
#endif
    }
    return %orig;
}
%end

// ---------------------------------------------------------------- optional log cleaner
static void cleanFFDocs(void) {
    NSString *docs = [NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES) firstObject];
    if (!docs) return;
    NSArray *names = @[@"reportnew.db", @"ffrttc_log.txt", @"ff_magicvoice_engine_log.txt",
                       @"beeltalk_session.db", @"Free Fire Screenshot.png"];
    NSFileManager *fm = [NSFileManager defaultManager];
    for (NSString *n in names) {
        NSString *p = [docs stringByAppendingPathComponent:n];
        if ([fm fileExistsAtPath:p]) {
            [fm removeItemAtPath:p error:nil];
            ffLog(@"cleaned %@", n);
        }
    }
}

%ctor {
    @autoreleasepool {
        ffLog(@"loaded uid=%d", getuid());
#if CLEAN_LOGS_ON_START
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC), dispatch_get_main_queue(), ^{
            cleanFFDocs();
        });
#endif
    }
}
