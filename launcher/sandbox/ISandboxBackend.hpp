// SPDX-License-Identifier: GPL-3.0-only
#pragma once

#include "SandboxConfig.hpp"
#include <QString>
#include <memory>

class QProcess;

/**
 * Platform-specific sandbox backend.
 * Implementations must fail closed: if the sandbox cannot be established,
 * start() must return false and set an error string.
 */
class ISandboxBackend {
public:
    virtual ~ISandboxBackend() = default;

    // Human-readable name for logs ("Linux bubblewrap", "Windows AppContainer", ...)
    virtual QString name() const = 0;

    // True if this backend can actually run on the current machine
    virtual bool isAvailable(QString* reason = nullptr) const = 0;

    /**
     * Prepare and start the process inside the sandbox.
     * On success the QProcess is running and ownership stays with the caller.
     * On failure the process is not started and errorOut contains a reason.
     */
    virtual bool start(QProcess& process, const SandboxConfig& config, QString* errorOut) = 0;
};

using SandboxBackendPtr = std::unique_ptr<ISandboxBackend>;
