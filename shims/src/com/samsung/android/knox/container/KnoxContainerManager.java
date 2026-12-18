package com.samsung.android.knox.container;

import com.samsung.shim.ShimUnavailable;

/**
 * Fake Knox container manager: there is no container, ever.
 * Original stub; see EnterpriseDeviceManager for the policy.
 */
public final class KnoxContainerManager {

    private static final KnoxContainerManager INSTANCE =
            new KnoxContainerManager();

    private KnoxContainerManager() {
    }

    public static KnoxContainerManager getInstance() {
        return INSTANCE;
    }

    public boolean isContainerAvailable() {
        return ShimUnavailable.featureAvailable();
    }

    /** No container id exists; -1 is the "none" answer. */
    public int getContainerId() {
        return ShimUnavailable.unsupported();
    }

    public boolean isInsideContainer() {
        return ShimUnavailable.featureAvailable();
    }
}
