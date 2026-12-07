// SPDX-License-Identifier: GPL-3.0-only
#include "Sandbox.hpp"
#include "backends/NullBackend.hpp"

#ifdef Q_OS_LINUX
#include "backends/LinuxBubblewrap.hpp"
#endif

#include <QDebug>
#include <QProcess>

SandboxBackendPtr Sandbox::createBackend()
{
#ifdef Q_OS_LINUX
    {
        auto linux = std::make_unique<LinuxBubblewrap>();
        if (linux->isAvailable())
            return linux;
        qWarning() << "Sandbox: Linux bubblewrap not available:" << (linux->isAvailable(nullptr) ? "" : "missing bwrap");
    }
#endif

    // Fallback — never pretend a sandbox exists when it does not
    return std::make_unique<NullBackend>();
}

bool Sandbox::isSupported(QString* reason)
{
    auto backend = createBackend();
    if (backend->name().startsWith(QStringLiteral("null"))) {
        if (reason)
            *reason = QStringLiteral("No isolating sandbox backend available on this platform yet");
        return false;
    }
    return backend->isAvailable(reason);
}

bool Sandbox::start(QProcess& process, ISandboxBackend& backend,
                    const SandboxConfig& config, QString* errorOut)
{
    if (!config.enabled) {
        NullBackend nullBackend;
        return nullBackend.start(process, config, errorOut);
    }

    if (!backend.isAvailable(errorOut)) {
        if (errorOut && errorOut->isEmpty())
            *errorOut = QStringLiteral("Sandbox backend '%1' is not available").arg(backend.name());
        return false; // fail closed
    }

    qDebug() << "Sandbox: starting with backend" << backend.name();
    return backend.start(process, config, errorOut);
}
