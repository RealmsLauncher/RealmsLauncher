// SPDX-License-Identifier: GPL-3.0-only
#pragma once

#include "../ISandboxBackend.hpp"

/**
 * Linux sandbox using bubblewrap (bwrap).
 *
 * No root required. Fails closed if bwrap is missing or cannot start.
 * Grants only the paths listed in SandboxConfig plus a minimal set of
 * system paths needed for a working JVM and Minecraft.
 */
class LinuxBubblewrap : public ISandboxBackend {
public:
    QString name() const override { return QStringLiteral("Linux bubblewrap"); }
    bool isAvailable(QString* reason = nullptr) const override;
    bool start(QProcess& process, const SandboxConfig& config, QString* errorOut) override;

private:
    QString findBwrap() const;
    QStringList buildArgs(const SandboxConfig& config) const;
};
