package com.samsung.android.knox;

import com.samsung.shim.ShimUnavailable;

/**
 * Fake Knox entry point.
 *
 * This is an original stub written for this project. It ships no
 * Knox code, no attestation, and no service: every query answers
 * "not available" so allowlisted Samsung apps that only reference
 * Knox APIs can start and run without it.
 *
 * The surface is intentionally minimal. It grows only when the
 * donor audit or a runtime log proves a kept app needs a specific
 * method, and only with "not available" semantics. Methods that
 * would imply real device-owner, container, or attestation
 * capability are never faked into looking available.
 */
public final class EnterpriseDeviceManager {

    private static final EnterpriseDeviceManager INSTANCE =
            new EnterpriseDeviceManager();

    private EnterpriseDeviceManager() {
    }

    /** Apps expect an instance; the instance reports unavailable. */
    public static EnterpriseDeviceManager getInstance() {
        return INSTANCE;
    }

    /** Knox does not exist on this ROM. */
    public boolean isKnoxAvailable() {
        return ShimUnavailable.featureAvailable();
    }

    /** No enterprise container is ever active. */
    public boolean isContainerActive() {
        return ShimUnavailable.featureAvailable();
    }

    /** No device-admin enrollment is offered. */
    public boolean isAdminActive() {
        return ShimUnavailable.featureAvailable();
    }

    /** API level is reported as unsupported, never spoofed. */
    public int getApiLevel() {
        return ShimUnavailable.unsupported();
    }
}
