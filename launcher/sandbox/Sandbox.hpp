// SPDX-License-Identifier: GPL-3.0-only
#pragma once

#include "ISandboxBackend.hpp"
#include "SandboxConfig.hpp"
#include <QString>
#include <memory>

class QProcess;

/**
 * High-level sandbox facade used by the launch path.
 * Picks the best available backend for the current platform.
 */
class Sandbox {
public:
    // Create a backend appropriate for this OS. Never returns null.
    static SandboxBackendPtr createBackend();

    // Convenience: true if any real (non-null) backend is available
    static bool isSupported(QString* reason = nullptr);

    // Start the process using the given backend + config.
    // Returns false and fills errorOut on failure (fail-closed).
    static bool start(QProcess& process, ISandboxBackend& backend,
                      const SandboxConfig& config, QString* errorOut);
};
