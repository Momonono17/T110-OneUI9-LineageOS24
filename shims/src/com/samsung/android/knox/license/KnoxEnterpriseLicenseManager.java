package com.samsung.android.knox.license;

import com.samsung.shim.ShimUnavailable;

/**
 * Fake Knox license manager: no license, no activation, no
 * network call, no background service. Original stub.
 */
public final class KnoxEnterpriseLicenseManager {

    private static final KnoxEnterpriseLicenseManager INSTANCE =
            new KnoxEnterpriseLicenseManager();

    private KnoxEnterpriseLicenseManager() {
    }

    public static KnoxEnterpriseLicenseManager getInstance() {
        return INSTANCE;
    }

    public boolean isLicenseActivated() {
        return ShimUnavailable.featureAvailable();
    }

    /** Activation is refused cleanly instead of prompting. */
    public int activateLicense(String licenseKey) {
        return ShimUnavailable.unsupported();
    }
}
