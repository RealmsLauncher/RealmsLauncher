// SPDX-License-Identifier: GPL-3.0-only
#pragma once

#include "../ISandboxBackend.hpp"

/**
 * Explicit no-op backend. Used when sandboxing is disabled or
 * when no platform backend is available. Logs clearly so we never
 * pretend a sandbox exists when it does not.
 */
class NullBackend : public ISandboxBackend {
public:
    QString name() const override { return QStringLiteral("null (no sandbox)"); }
    bool isAvailable(QString* reason = nullptr) const override;
    bool start(QProcess& process, const SandboxConfig& config, QString* errorOut) override;
};
