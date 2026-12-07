// SPDX-License-Identifier: GPL-3.0-only
#include "NullBackend.hpp"

#include <QProcess>
#include <QDebug>

bool NullBackend::isAvailable(QString* reason) const
{
    // Always "available" — it is the explicit no-op fallback.
    if (reason)
        *reason = QString();
    return true;
}

bool NullBackend::start(QProcess& process, const SandboxConfig& config, QString* errorOut)
{
    if (config.program.isEmpty()) {
        if (errorOut)
            *errorOut = QStringLiteral("NullBackend: program path is empty");
        return false;
    }

    qWarning() << "Sandbox: using NullBackend — process is NOT isolated:";
    qWarning() << "  program:" << config.program;
    qWarning() << "  cwd:" << config.workingDirectory;

    if (!config.workingDirectory.isEmpty())
        process.setWorkingDirectory(config.workingDirectory);

    process.start(config.program, config.arguments);

    if (!process.waitForStarted(10000)) {
        if (errorOut)
            *errorOut = QStringLiteral("NullBackend: failed to start process: %1").arg(process.errorString());
        return false;
    }

    return true;
}
