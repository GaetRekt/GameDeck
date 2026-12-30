/* SPDX-License-Identifier: MIT
 * Copyright (c) 2026 GameDeck contributors.
 * Relocate only the audited Xvfb server's xkbcomp directory.
 * No libc dependency, binary patch or global environment change.
 */
extern char *XkbBinDirectory __attribute__((weak));
__attribute__((constructor)) static void configure(void) {
    if (&XkbBinDirectory)
        XkbBinDirectory = "/tmp/runtime/helpers";
}
