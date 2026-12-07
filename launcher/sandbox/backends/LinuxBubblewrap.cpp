// SPDX-License-Identifier: GPL-3.0-only
#include "LinuxBubblewrap.hpp"

#include <QDebug>
#include <QFileInfo>
#include <QProcess>
#include <QStandardPaths>

QString LinuxBubblewrap::findBwrap() const
{
    QString path = QStandardPaths::findExecutable(QStringLiteral("bwrap"));
    if (!path.isEmpty())
        return path;

    const QStringList candidates = {
        QStringLiteral("/usr/bin/bwrap"),
        QStringLiteral("/bin/bwrap"),
        QStringLiteral("/usr/local/bin/bwrap"),
    };
    for (const auto& c : candidates) {
        if (QFileInfo::exists(c) && QFileInfo(c).isExecutable())
            return c;
    }
    return {};
}

bool LinuxBubblewrap::isAvailable(QString* reason) const
{
    if (findBwrap().isEmpty()) {
        if (reason)
            *reason = QStringLiteral("bubblewrap (bwrap) not found in PATH or common locations");
        return false;
    }
    if (reason)
        *reason = QString();
    return true;
}

QStringList LinuxBubblewrap::buildArgs(const SandboxConfig& config) const
{
    QStringList args;

    // Core isolation namespaces. Keep network and IPC for Minecraft/JVM.
    args << QStringLiteral("--unshare-user")
         << QStringLiteral("--unshare-pid")
         << QStringLiteral("--unshare-uts")
         << QStringLiteral("--unshare-cgroup");

    args << QStringLiteral("--die-with-parent");

    args << QStringLiteral("--dev") << QStringLiteral("/dev")
         << QStringLiteral("--proc") << QStringLiteral("/proc");

    args << QStringLiteral("--tmpfs") << QStringLiteral("/tmp");

    // Read-only system roots required by the JVM and shared libraries
    const QStringList roSystem = {
        QStringLiteral("/usr"),
        QStringLiteral("/lib"),
        QStringLiteral("/lib64"),
        QStringLiteral("/bin"),
        QStringLiteral("/sbin"),
        QStringLiteral("/etc"),
    };
    for (const auto& p : roSystem) {
        if (QFileInfo::exists(p))
            args << QStringLiteral("--ro-bind") << p << p;
    }

    auto bindRo = [&](const QString& hostPath) {
        if (hostPath.isEmpty())
            return;
        QFileInfo fi(hostPath);
        if (!fi.exists())
            return;
        const QString target = fi.absoluteFilePath();
        args << QStringLiteral("--ro-bind") << target << target;
    };

    auto bindRw = [&](const QString& hostPath) {
        if (hostPath.isEmpty())
            return;
        QFileInfo fi(hostPath);
        if (!fi.exists())
            return;
        const QString target = fi.absoluteFilePath();
        args << QStringLiteral("--bind") << target << target;
    };

    bindRw(config.instancePath);
    bindRo(config.javaHome);
    bindRw(config.nativesPath);

    for (const auto& jar : config.classpathEntries)
        bindRo(jar);

    for (const auto& p : config.extraReadPaths)
        bindRo(p);
    for (const auto& p : config.extraReadWritePaths)
        bindRw(p);

    if (!config.workingDirectory.isEmpty())
        args << QStringLiteral("--chdir") << config.workingDirectory;

    args << config.program;
    args << config.arguments;

    return args;
}

bool LinuxBubblewrap::start(QProcess& process, const SandboxConfig& config, QString* errorOut)
{
    const QString bwrap = findBwrap();
    if (bwrap.isEmpty()) {
        if (errorOut)
            *errorOut = QStringLiteral("bubblewrap (bwrap) not found");
        return false;
    }

    if (config.program.isEmpty()) {
        if (errorOut)
            *errorOut = QStringLiteral("LinuxBubblewrap: program path is empty");
        return false;
    }

    if (config.instancePath.isEmpty()) {
        if (errorOut)
            *errorOut = QStringLiteral("LinuxBubblewrap: instancePath is required");
        return false;
    }

    const QStringList args = buildArgs(config);

    qDebug() << "Sandbox (bwrap):" << bwrap << args;

    // --chdir is applied inside the sandbox; outer cwd can stay default
    process.start(bwrap, args);

    if (!process.waitForStarted(15000)) {
        if (errorOut)
            *errorOut = QStringLiteral("LinuxBubblewrap: failed to start bwrap: %1").arg(process.errorString());
        return false;
    }

    return true;
}
