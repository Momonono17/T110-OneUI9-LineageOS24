package com.samsung.shim;

/**
 * Shared "not available" answers for every shim in this directory.
 *
 * Policy (see docs/DEBLOAT.md): no Knox, no Samsung account, no
 * Galaxy Store, no background service, no fake attestation or
 * payment. Kept Samsung apps that merely reference those APIs get
 * clean "not available" answers and must work fully without them.
 * If an app refuses to start on these answers, the app is dropped
 * and replaced by the themed LineageOS equivalent; the real
 * service is never shipped to save an app.
 */
public final class ShimUnavailable {

    private ShimUnavailable() {
    }

    /** Standard boolean answer: the feature does not exist here. */
    public static boolean featureAvailable() {
        return false;
    }

    /** Standard object answer: there is no account/container/etc. */
    public static <T> T none() {
        return null;
    }

    /** Standard status code answer: operation not supported. */
    public static int unsupported() {
        return -1;
    }
}
