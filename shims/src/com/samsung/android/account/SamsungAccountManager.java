package com.samsung.android.account;

import com.samsung.shim.ShimUnavailable;

/**
 * Samsung account shim: permanently signed out.
 *
 * No Samsung account, no Galaxy Store, no sign-in prompt, no
 * background service. Kept apps must work fully signed out; if
 * one cannot, it is dropped (see docs/DEBLOAT.md). Original stub
 * written for this project.
 */
public final class SamsungAccountManager {

    private static final SamsungAccountManager INSTANCE =
            new SamsungAccountManager();

    private SamsungAccountManager() {
    }

    public static SamsungAccountManager getInstance() {
        return INSTANCE;
    }

    public boolean isSignedIn() {
        return ShimUnavailable.featureAvailable();
    }

    /** There is no account id. */
    public String getAccountId() {
        return ShimUnavailable.none();
    }

    /** There is no account email. */
    public String getAccountEmail() {
        return ShimUnavailable.none();
    }

    /**
     * Sign-in is refused cleanly. Callers must treat this as
     * "feature unavailable", never retry in a loop and never
     * show a prompt on our behalf.
     */
    public int signIn() {
        return ShimUnavailable.unsupported();
    }

    /** Signing out of nothing always succeeds trivially. */
    public int signOut() {
        return 0;
    }
}
